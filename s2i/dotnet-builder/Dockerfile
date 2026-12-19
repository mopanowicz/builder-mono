FROM localhost/base-builder:dev

LABEL io.k8s.description="S2I builder image for .NET (SDK 10.0 LTS)"

ENV DOTNET_VERSION=10.0 \
    DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1 \
    DOTNET_NOLOGO=true \
    DOTNET_CLI_HOME=/opt/app-root \
    DOTNET_RUNNING_IN_CONTAINER=true \
    NUGET_PACKAGES=/opt/app-root/.nuget/packages

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        dotnet-sdk-${DOTNET_VERSION} && \
    microdnf clean all && \
    chmod +x /usr/libexec/s2i/*

USER 1001
