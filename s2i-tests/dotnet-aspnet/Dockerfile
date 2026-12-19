FROM localhost/dotnet-builder:dev AS builder

ARG RUN_TESTS=true

COPY --chown=1001:0 . /tmp/src
RUN RUN_TESTS=${RUN_TESTS} /usr/libexec/s2i/assemble

FROM localhost/dotnet-runtime:dev

COPY --from=builder --chown=1001:0 /opt/app-root/src /opt/app-root/src
