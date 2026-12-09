#!/usr/bin/env bash
# One-click demo for macOS/Linux: venv, dependencies, tests, dashboard.
# Usage: ./start_demo.sh            (real broker 192.168.232.253)
#        ./start_demo.sh localhost  (own broker, e.g. Mosquitto + tools/simulator.py)
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
python -m pip install -q -r requirements-dev.txt
echo; echo "=== Automated tests ==="; python -m pytest
echo; echo "=== RAG knowledge base ==="
python agent/agent.py build-kb
python agent/agent.py search "reconnect after broker connection lost" -k 2
[ -n "$1" ] && export MQTT_HOST="$1"
# Port 5000 is taken by AirPlay Receiver on macOS, so default to 5050.
export HTTP_PORT="${HTTP_PORT:-5050}"
echo; echo "=== Dashboard: http://localhost:$HTTP_PORT (Ctrl+C to stop) ==="
(sleep 2; command -v open >/dev/null && open "http://localhost:$HTTP_PORT" || xdg-open "http://localhost:$HTTP_PORT" || true) >/dev/null 2>&1 &
python app.py
