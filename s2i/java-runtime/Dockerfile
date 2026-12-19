FROM rockylinux:9-minimal

LABEL io.k8s.description="S2I runtime image for Java (JRE only)" \
      io.openshift.s2i.scripts-url="image:///usr/libexec/s2i" \
      maintainer="platform-team"

ENV HOME=/opt/app-root \
    JAVA_VERSION=25

ENV JAVA_HOME=/usr/lib/jvm/java-${JAVA_VERSION}-openjdk
ENV PATH="${JAVA_HOME}/bin:${PATH}"

COPY ./s2i/bin/ /usr/libexec/s2i

RUN microdnf update -y --nodocs --setopt=install_weak_deps=0 && \
    microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        ca-certificates \
        java-${JAVA_VERSION}-openjdk-headless && \
    microdnf clean all && \
    mkdir -p /opt/app-root/src && \
    chmod +x /usr/libexec/s2i/* && \
    chown -R 1001:0 /opt/app-root /usr/libexec/s2i && \
    chmod -R g=u /opt/app-root

USER 1001
WORKDIR /opt/app-root/src
EXPOSE 8080
CMD ["/usr/libexec/s2i/run"]
