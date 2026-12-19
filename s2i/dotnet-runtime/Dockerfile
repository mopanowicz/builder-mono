FROM localhost/base-runtime:dev

ENV DOTNET_VERSION=10.0 \
    DOTNET_RUNNING_IN_CONTAINER=true \
    ASPNETCORE_HTTP_PORTS=8080

LABEL io.k8s.description="S2I runtime image for .NET (ASP.NET Core 10.0 LTS runtime only, no SDK)" \
      io.builder-mono.runtime.id="dotnet-${DOTNET_VERSION}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        aspnetcore-runtime-${DOTNET_VERSION} \
        libicu && \
    microdnf clean all && \
    chmod +x /usr/libexec/s2i/*

USER 1001
EXPOSE 8080
