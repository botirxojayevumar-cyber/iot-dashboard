// Jenkins CI/CD pipeline for the IoT monitoring dashboard.
// Job type: "Pipeline script from SCM" -> Git -> this repository, branch main.
// Requirements on the Jenkins agent: git, docker, curl.
pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    // Detect new commits on GitHub automatically: Jenkins checks the
    // repository every 2 minutes (works even in a closed lab network where
    // GitHub webhooks cannot reach Jenkins).
    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        IMAGE_NAME     = 'iot-dashboard'
        CONTAINER_NAME = 'iot-dashboard'
        HOST_PORT      = '5080'
        // Global Jenkins variables (jenkins/casc.yaml) override these defaults.
        MQTT_HOST      = "${env.MQTT_HOST ?: '192.168.232.253'}"
        MQTT_PORT      = '1883'
        // Host where the published port is reachable from the Jenkins agent:
        // 127.0.0.1 for Jenkins on the host, host.docker.internal for Jenkins in Docker.
        DEPLOY_HOST    = "${env.DEPLOY_HOST ?: '127.0.0.1'}"
    }

    stages {
        stage('1. Checkout from GitHub') {
            steps {
                checkout scm
                sh 'git log -1 --oneline'
            }
        }

        stage('2. Validate Python syntax') {
            steps {
                sh '''
                    docker run --rm -v "$WORKSPACE:/src:ro" -w /src python:3.12-slim \
                      sh -c 'PYTHONPYCACHEPREFIX=/tmp/pyc python -m compileall -q app.py dashboard tests tools'
                '''
            }
        }

        stage('3. Automated tests') {
            steps {
                // MQTT_ENABLED=0: tests never touch the real broker or Arduino.
                sh '''
                    docker run --rm -v "$WORKSPACE:/src" -w /src -e MQTT_ENABLED=0 \
                      python:3.12-slim sh -c '
                        pip install --no-cache-dir -q -r requirements-dev.txt &&
                        PYTHONPYCACHEPREFIX=/tmp/pyc python -m pytest -v -p no:cacheprovider \
                          --junitxml=test-results.xml'
                '''
            }
            post {
                always { junit allowEmptyResults: true, testResults: 'test-results.xml' }
            }
        }

        stage('4. Build Docker image') {
            steps {
                sh '''
                    docker build -t $IMAGE_NAME:$BUILD_NUMBER -t $IMAGE_NAME:latest .
                '''
            }
        }

        stage('5. Deploy') {
            steps {
                sh '''
                    docker rm -f $CONTAINER_NAME || true
                    docker run -d \
                      --name $CONTAINER_NAME \
                      --restart unless-stopped \
                      -p $HOST_PORT:5000 \
                      -e MQTT_HOST=$MQTT_HOST \
                      -e MQTT_PORT=$MQTT_PORT \
                      $IMAGE_NAME:$BUILD_NUMBER
                '''
            }
        }

        stage('6. Verify availability') {
            steps {
                sh '''
                    curl --fail --silent --show-error --retry 15 --retry-delay 2 \
                         --retry-all-errors --max-time 5 http://$DEPLOY_HOST:$HOST_PORT/health
                    curl --fail --silent --max-time 5 http://$DEPLOY_HOST:$HOST_PORT/ | grep -q "IoT Dashboard"
                    curl --fail --silent --max-time 5 http://$DEPLOY_HOST:$HOST_PORT/api/status
                    echo
                    echo "Dashboard is available at http://localhost:$HOST_PORT/"
                '''
            }
        }
    }

    post {
        success {
            echo "Build #${env.BUILD_NUMBER} deployed successfully."
            // Keep only the last 3 images.
            sh 'docker images $IMAGE_NAME --format "{{.Tag}}" | grep -E "^[0-9]+$" | sort -rn | tail -n +4 | xargs -r -I{} docker rmi $IMAGE_NAME:{} || true'
        }
        failure {
            echo 'Pipeline failed — container state and logs:'
            sh 'docker ps -a --filter name=$CONTAINER_NAME; docker logs --tail 50 $CONTAINER_NAME || true'
        }
    }
}
