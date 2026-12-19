# builder-mono

A reusable Source-to-Image (S2I) builder and runtime image foundation built on Rocky Linux 9 minimal for **Java**, **Node.js**, **Go**, **.NET**, and **Python** applications.

## Overview

This repository separates build-time and runtime responsibilities into paired S2I images:

- **Builders** (`base-builder` -> `java-builder`, `nodejs-builder`, `golang-builder`, `dotnet-builder`, `python-builder`) install dependencies and compile or package application source code from `/tmp/src` into `/opt/app-root/src`.
- **Runtimes** (`base-runtime` -> `java-runtime`, `nodejs-runtime`, `golang-runtime`, `dotnet-runtime`, `python-runtime`) contain only the minimal runtime environment needed to execute the built artifact — with no build tools, package managers, or compilers.
- **Security**: All builder and runtime containers run as non-root user `1001`.
- **Supported workflows**:
  - **Java**: Maven and Gradle (Spring Boot and Quarkus), using Rocky OpenJDK 25.
  - **Node.js**: Lockfile-driven npm, Yarn (Classic/Berry), and pnpm.
  - **Go**: Static binaries built via `go build` or `Makefile`.
  - **.NET**: ASP.NET Core / .NET 10 LTS applications built with Rocky's .NET SDK and executed on the ASP.NET Core runtime.
  - **Python**: Python 3.14 applications (`pip` or `uv`) built into an isolated virtualenv (`/opt/app-root/venv`, without `pip`/`uv`) and executed with Gunicorn, Uvicorn, or plain `python`.

Tool versions are defined in each image's `Dockerfile`. Image conventions and contributor guidelines live in [AGENTS.md](./AGENTS.md).

## Repository layout

```text
.
├── s2i/
│   ├── base-builder/         # Common builder base image (OS updates, common packages, S2I dirs)
│   ├── base-runtime/         # Common runtime base image (OS updates, ca-certificates, user 1001, S2I dirs)
│   ├── java-builder/         # Java build image; compiles Maven/Gradle apps
│   ├── java-runtime/         # Java runtime image; JRE only
│   ├── nodejs-builder/       # Node.js build image; installs/builds app
│   ├── nodejs-runtime/       # Node.js runtime image; no package managers
│   ├── golang-builder/       # Go build image; compiles a static binary (go build / make)
│   ├── golang-runtime/       # Go runtime image; binary only, no Go toolchain
│   ├── dotnet-builder/       # .NET build image; restores/tests/publishes .NET 10 LTS apps
│   ├── dotnet-runtime/       # .NET runtime image; ASP.NET Core 10 LTS runtime only, no SDK
│   ├── python-builder/       # Python 3.14 build image; builds venv via uv (uv.lock) or pip
│   └── python-runtime/       # Python 3.14 runtime image; interpreter only, no pip, uv, or compilers
├── s2i-tests/
│   ├── spring-boot-{maven,gradle}/
│   ├── quarkus-{maven,gradle}/
│   ├── nodejs-{npm,yarn,pnpm}/
│   ├── golang-{build,make}/
│   ├── dotnet-aspnet/
│   └── python-flask{,-uv}/
├── scripts/
│   └── rebase.py             # OCI runtime-image rebase prototype (swaps base layers without rebuild)
├── Makefile
├── AGENTS.md
├── README.md
└── .gitignore
```

Each test app in `s2i-tests/<app>/` can override its HTTP health-check path by defining `S2I_TEST_HEALTH_PATH_<app>` in `s2i-tests/<app>/test-config.mk` (default: `/health`).

## Command cheat sheet

Commands use `podman` if available and fall back to `docker`.

| Target | Description |
| --- | --- |
| `make build` | Build all builder and runtime images. |
| `make build-base` | Build the common `base-builder` and `base-runtime` images. |
| `make build-java` / `make build-nodejs` / `make build-golang` / `make build-dotnet` / `make build-python` | Build images for one language (including base images). |
| `make test` | Run all S2I end-to-end tests. |
| `make test-java` / `make test-nodejs` / `make test-golang` / `make test-dotnet` / `make test-python` | Test all examples for one language. |
| `make test-<app>` | Test one example (e.g., `make test-spring-boot-maven`, `make test-nodejs-pnpm`, `make test-golang-make`, `make test-dotnet-aspnet`, `make test-python-flask`). |
| `make test-rebase` | Verify OCI runtime-image rebasing and ABI mismatch protection via `scripts/rebase.py`. |
| `make clean` | Remove test images. |

List all targets in the `Makefile`:

```bash
make -qp | awk -F: '/^[a-zA-Z0-9][^$#[:space:]]*:/ { print $1 }' | sort -u
```

Scan a built runtime image for CVEs:

```bash
trivy image localhost/java-runtime:dev
```
