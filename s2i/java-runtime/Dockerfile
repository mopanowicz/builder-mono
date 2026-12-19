FROM localhost/base-runtime:dev

LABEL io.k8s.description="S2I runtime image for Java (JRE only)"

ENV JAVA_VERSION=25
ENV JAVA_HOME=/usr/lib/jvm/java-${JAVA_VERSION}-openjdk
ENV PATH="${JAVA_HOME}/bin:${PATH}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        java-${JAVA_VERSION}-openjdk-headless && \
    microdnf clean all && \
    chmod +x /usr/libexec/s2i/*

USER 1001
EXPOSE 8080
