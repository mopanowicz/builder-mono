FROM localhost/java-builder:dev AS builder

ARG GRADLE_ARGS="build --no-daemon"

COPY --chown=1001:0 . /tmp/src
RUN GRADLE_ARGS="${GRADLE_ARGS}" /usr/libexec/s2i/assemble

FROM localhost/java-runtime:dev

COPY --from=builder --chown=1001:0 /opt/app-root/src/app.jar /opt/app-root/src/app.jar
