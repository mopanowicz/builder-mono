FROM localhost/nodejs-builder:dev AS builder

COPY --chown=1001:0 . /tmp/src
RUN /usr/libexec/s2i/assemble

FROM localhost/nodejs-runtime:dev

COPY --from=builder --chown=1001:0 /opt/app-root/src /opt/app-root/src
