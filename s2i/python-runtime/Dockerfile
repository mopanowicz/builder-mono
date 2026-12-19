FROM localhost/base-runtime:dev

ENV PYTHON_VERSION=3.14 \
    VENV_DIR=/opt/app-root/venv \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    PATH="/opt/app-root/venv/bin:/usr/local/bin:${PATH}"

LABEL io.k8s.description="S2I runtime image for Python (3.14 runtime only, no pip or compiler)" \
      io.builder-mono.runtime.id="python-${PYTHON_VERSION}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        python${PYTHON_VERSION} && \
    microdnf clean all && \
    ln -sf "/usr/bin/python${PYTHON_VERSION}" /usr/local/bin/python && \
    ln -sf "/usr/bin/python${PYTHON_VERSION}" /usr/local/bin/python3 && \
    chmod +x /usr/libexec/s2i/*

USER 1001
EXPOSE 8080
