#!/usr/bin/env bash
# Starts Jenkins in Docker with the iot-dashboard pipeline already created.
# Usage: ./start_jenkins.sh https://github.com/<user>/iot-dashboard.git [mqtt-host]
#   mqtt-host defaults to 192.168.232.253 (lab); use host.docker.internal for a broker on this computer.
set -euo pipefail
REPO_URL="${1:?repository URL required}"
MQTT_HOST="${2:-192.168.232.253}"
DOCKER="${DOCKER:-docker}"
cd "$(dirname "$0")"

# JENKINS_HOME is mounted at the SAME path inside the container, so that the
# pipeline's "docker run -v $WORKSPACE:/src" refers to a path the host Docker engine sees.
JHOME="$HOME/jenkins_home"
mkdir -p "$JHOME"

"$DOCKER" build -t iot-jenkins .
"$DOCKER" rm -f jenkins >/dev/null 2>&1 || true
"$DOCKER" run -d --name jenkins --restart unless-stopped \
  -u root \
  -p 8080:8080 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$JHOME:$JHOME" \
  -e JENKINS_HOME="$JHOME" \
  -e REPO_URL="$REPO_URL" \
  -e MQTT_HOST="$MQTT_HOST" \
  -e DEPLOY_HOST=host.docker.internal \
  iot-jenkins

echo "Waiting for Jenkins..."
for i in $(seq 1 60); do curl -fs -o /dev/null http://localhost:8080/login && break; sleep 3; done
echo "Jenkins: http://localhost:8080  (login admin / admin)"
