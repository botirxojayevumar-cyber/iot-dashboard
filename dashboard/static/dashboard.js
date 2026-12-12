// Polls the JSON API once per second and updates the page in place,
// so the dashboard refreshes without reloading the page.
(function () {
  "use strict";
  const POLL_MS = 1000;
  const COLORS = ["#2a6fdb", "#e07a10", "#1b9e5a", "#b8336a", "#7048e8", "#0b8a8a"];
  const STATUS_TEXT = {
    connected: "MQTT connected",
    connecting: "MQTT not connected — retrying…",
    reconnecting: "MQTT not connected — retrying…",
    disconnected: "MQTT disconnected",
    error: "MQTT error",
    stopped: "MQTT stopped",
    disabled: "MQTT disabled",
  };

  // Shown when the broker is not connected (or a sensor has sent nothing yet):
  // every indicator is zero. Field names match the measured Arduino payloads.
  const ZERO = {
    thermo: { values: { temperature: 0, humidity: 0 }, units: { temperature: "°C", humidity: "%RH" } },
    distance: { values: { distance: 0 }, units: { distance: "mm" } },
    knob: { values: { value: 0, pressed: false }, units: {} },
    movement: { values: { x: 0, y: 0, z: 0, roll: 0, pitch: 0, yaw: 0 },
                units: { x: "g", y: "g", z: "g", roll: "°/s", pitch: "°/s", yaw: "°/s" } },
    buttons: { values: { A: false, B: false, C: false }, units: {} },
  };

  function showZero(name, card, offline) {
    const zero = ZERO[name] || { values: {}, units: {} };
    renderValues(card.querySelector("[data-role=values]"), zero.values, zero.units);
    const badge = card.querySelector("[data-role=badge]");
    badge.textContent = offline ? "offline" : "no data";
    badge.className = "badge" + (offline ? " offline" : "");
    card.querySelector("[data-role=age]").textContent = "";
    const canvas = card.querySelector("[data-role=chart]");
    canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
  }

  function fmt(value) {
    if (typeof value === "number") {
      return Number.isInteger(value) ? String(value) : value.toFixed(2);
    }
    return String(value);
  }

  function renderStatus(mqtt) {
    const el = document.getElementById("status");
    // Anything other than "connected" is shown in red.
    el.className = "status " + (mqtt.connected ? "status-connected" : "status-disconnected");
    let text = STATUS_TEXT[mqtt.state] || mqtt.state;
    if (!mqtt.connected && mqtt.last_error) text += " (" + mqtt.last_error + ")";
    document.getElementById("status-text").textContent = text;
    document.getElementById("stat-reconnects").textContent = mqtt.reconnects || 0;
  }

  function renderValues(container, values, units) {
    container.replaceChildren();
    Object.keys(values).forEach(function (field) {
      const value = values[field];
      const metric = document.createElement("div");
      metric.className = "metric";
      const label = document.createElement("div");
      label.className = "label";
      label.textContent = field;
      const val = document.createElement("span");
      val.className = "val";
      if (typeof value === "boolean") {
        val.textContent = value ? "ON" : "OFF";
        val.classList.add(value ? "bool-on" : "bool-off");
      } else {
        val.textContent = value === null ? "—" : fmt(value);
      }
      metric.append(label, val);
      if (units && units[field]) {
        const unit = document.createElement("span");
        unit.className = "unit";
        unit.textContent = units[field];
        metric.append(unit);
      }
      container.append(metric);
    });
  }

  function drawChart(canvas, points) {
    const ctx = canvas.getContext("2d");
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    if (!points.length) return;
    const fields = Object.keys(points[points.length - 1].values).filter(function (f) {
      return typeof points[points.length - 1].values[f] === "number" ||
             typeof points[points.length - 1].values[f] === "boolean";
    });
    if (!fields.length) return;
    fields.forEach(function (field, i) {
      const ys = points.map(function (p) { const v = p.values[field]; return typeof v === "boolean" ? (v ? 1 : 0) : v; })
                       .filter(function (v) { return typeof v === "number"; });
      if (ys.length < 2) return;
      let min = Math.min.apply(null, ys), max = Math.max.apply(null, ys);
      if (max === min) { max += 1; min -= 1; }
      ctx.strokeStyle = COLORS[i % COLORS.length];
      ctx.lineWidth = 2;
      ctx.beginPath();
      ys.forEach(function (y, j) {
        const x = (j / (ys.length - 1)) * (w - 4) + 2;
        const yy = h - 4 - ((y - min) / (max - min)) * (h - 8);
        if (j === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
      });
      ctx.stroke();
    });
  }

  async function fetchJson(url) {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(url + " -> HTTP " + response.status);
    return response.json();
  }

  async function poll() {
    try {
      const data = await fetchJson("/api/sensors");
      renderStatus(data.mqtt);
      const online = data.mqtt.connected === true;
      document.body.classList.toggle("offline", !online);
      const stats = await fetchJson("/api/status");
      document.getElementById("stat-received").textContent = online ? stats.messages.received : 0;
      document.getElementById("stat-invalid").textContent = online ? stats.messages.invalid : 0;
      document.getElementById("stat-unsupported").textContent = online ? stats.messages.unsupported : 0;

      for (const [name, sensor] of Object.entries(data.sensors)) {
        const card = document.getElementById("card-" + name);
        if (!card) continue;
        const badge = card.querySelector("[data-role=badge]");
        const age = card.querySelector("[data-role=age]");
        if (!online || !sensor.values) {
          showZero(name, card, !online);
          continue;
        }
        renderValues(card.querySelector("[data-role=values]"), sensor.values, sensor.units);
        badge.textContent = sensor.stale ? "stale" : "live";
        badge.className = "badge " + (sensor.stale ? "stale" : "live");
        age.textContent = "Updated " + sensor.age + " s ago · " + sensor.messages + " messages";
        const history = await fetchJson("/api/history/" + name + "?limit=60");
        drawChart(card.querySelector("[data-role=chart]"), history.points);
      }
      document.getElementById("last-poll").textContent = new Date().toLocaleTimeString();
      document.getElementById("error-line").textContent = "";
    } catch (err) {
      // The web server itself is unreachable: keep the last values on screen.
      document.getElementById("status").className = "status status-server";
      document.getElementById("status-text").textContent = "Dashboard server unreachable";
      document.getElementById("error-line").textContent = String(err);
    } finally {
      setTimeout(poll, POLL_MS);
    }
  }

  poll();
})();
