FROM localhost/base-runtime:dev

LABEL io.k8s.description="S2I runtime image for Go (compiled binary only, no toolchain)" \
      io.builder-mono.runtime.id="golang"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN chmod +x /usr/libexec/s2i/*

USER 1001
EXPOSE 8080
