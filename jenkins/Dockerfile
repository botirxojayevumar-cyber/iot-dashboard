# Jenkins with Docker CLI and the plugins the pipeline needs, configured as code.
FROM jenkins/jenkins:lts-jdk21

USER root
# Docker CLI only; the engine is the host's (Docker Desktop) via the mounted socket.
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker

COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

COPY casc.yaml /usr/share/jenkins/casc.yaml
ENV CASC_JENKINS_CONFIG=/usr/share/jenkins/casc.yaml \
    JAVA_OPTS=-Djenkins.install.runSetupWizard=false
