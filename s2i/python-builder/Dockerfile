FROM localhost/base-builder:dev

LABEL io.k8s.description="S2I builder image for Python (3.14, pip / uv)"

ENV PYTHON_VERSION=3.14 \
    UV_VERSION=0.13.17 \
    VENV_DIR=/opt/app-root/venv \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/tmp/uv-cache \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/app-root/venv/bin:/usr/local/bin:${PATH}"

COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i

RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 \
        gcc \
        gcc-c++ \
        make \
        python${PYTHON_VERSION} \
        python${PYTHON_VERSION}-devel \
        python${PYTHON_VERSION}-pip && \
    microdnf clean all && \
    curl -fsSL "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz" -o /tmp/uv.tar.gz && \
    tar -xzf /tmp/uv.tar.gz --strip-components=1 -C /usr/local/bin && \
    rm -f /tmp/uv.tar.gz && \
    ln -sf "/usr/bin/python${PYTHON_VERSION}" /usr/local/bin/python && \
    ln -sf "/usr/bin/python${PYTHON_VERSION}" /usr/local/bin/python3 && \
    chmod +x /usr/libexec/s2i/*

USER 1001
