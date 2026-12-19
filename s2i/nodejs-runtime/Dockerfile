FROM localhost/base-runtime:dev

LABEL io.k8s.description="S2I runtime image for Node.js (node + prod deps)" \
      io.builder-mono.runtime.id="nodejs-24"

ENV NODE_VERSION=24.22.2 \
    NODE_ENV=production \
    PORT=8080 \
    PATH="/usr/local/bin:${PATH}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

# Runtime only needs `node`: remove package managers and build tooling from the installed runtime image
RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        curl \
        tar \
        xz && \
    microdnf clean all && \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" -o /tmp/node.tar.xz && \
    tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 && \
    rm -f /tmp/node.tar.xz && \
    rm -rf /usr/local/lib/node_modules /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
           /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack \
           /usr/local/bin/yarn /usr/local/bin/yarnpkg /usr/local/bin/pnpm && \
    chmod +x /usr/libexec/s2i/*

USER 1001
EXPOSE 8080
