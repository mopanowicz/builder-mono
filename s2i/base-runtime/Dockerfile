FROM rockylinux:9-minimal

LABEL io.k8s.description="Common S2I base runtime image" \
      io.openshift.s2i.scripts-url="image:///usr/libexec/s2i" \
      io.builder-mono.runtime.os="rockylinux-9" \
      io.builder-mono.runtime.rebaseable="true" \
      maintainer="platform-team"

ENV HOME=/opt/app-root

RUN microdnf update -y --nodocs --setopt=install_weak_deps=0 && \
    microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        ca-certificates && \
    microdnf clean all && \
    useradd -u 1001 -g 0 -M -d /opt/app-root -s /sbin/nologin -c "Default Application User" default && \
    mkdir -p /opt/app-root/src /usr/libexec/s2i && \
    chown -R 1001:0 /opt/app-root /usr/libexec/s2i && \
    chmod -R g=u /opt/app-root /usr/libexec/s2i

WORKDIR /opt/app-root/src
CMD ["/usr/libexec/s2i/run"]
