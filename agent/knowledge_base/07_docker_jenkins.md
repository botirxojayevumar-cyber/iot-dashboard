# Docker and Jenkins CI/CD for a Flask application

## Dockerfile
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./
COPY dashboard/ ./dashboard/
EXPOSE 5000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')"
CMD ["python", "app.py"]
```
Copy requirements first so the dependency layer is cached. Configure the broker with
environment variables: `docker run -e MQTT_HOST=192.168.232.253 -p 5050:5000 image`.

## Jenkins declarative pipeline
```groovy
pipeline {
  agent any
  triggers { pollSCM('H/2 * * * *') }     // detects new commits on GitHub
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Syntax')   { steps { sh 'python3 -m compileall -q .' } }
    stage('Test')     { steps { sh 'python3 -m pytest --junitxml=r.xml' } }
    stage('Build')    { steps { sh 'docker build -t app:$BUILD_NUMBER .' } }
    stage('Deploy')   { steps { sh 'docker rm -f app || true; docker run -d --name app -p 5050:5000 app:$BUILD_NUMBER' } }
    stage('Verify')   { steps { sh 'curl --fail --retry 10 --retry-all-errors http://127.0.0.1:5050/health' } }
  }
}
```
Job type "Pipeline script from SCM" reads the Jenkinsfile from the repository.
`pollSCM` checks GitHub periodically; a GitHub webhook (`githubPush()` trigger, GitHub
plugin) reacts immediately but requires Jenkins to be reachable from the Internet.
