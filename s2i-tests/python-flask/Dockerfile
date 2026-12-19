FROM localhost/python-builder:dev AS builder

ARG RUN_TESTS=true

COPY --chown=1001:0 . /tmp/src
RUN RUN_TESTS=${RUN_TESTS} /usr/libexec/s2i/assemble

FROM localhost/python-runtime:dev

ENV APP_MODULE=app:app

COPY --from=builder --chown=1001:0 /opt/app-root/venv /opt/app-root/venv
COPY --from=builder --chown=1001:0 /opt/app-root/src /opt/app-root/src
