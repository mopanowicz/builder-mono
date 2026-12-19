FROM localhost/java-builder:dev AS builder

COPY --chown=1001:0 . /tmp/src
RUN /usr/libexec/s2i/assemble

FROM localhost/java-runtime:dev

COPY --from=builder --chown=1001:0 /opt/app-root/src/app.jar /opt/app-root/src/app.jar
