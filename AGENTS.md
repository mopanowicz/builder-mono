# AGENTS.md - S2I Builder & Runtime Images

Guidelines and invariants for modifying this repository. See [README.md](./README.md) for the project overview, repository layout, and `Makefile` target cheat sheet.

## Image Rules (`s2i/`)

- **Base images**: `base-builder` and `base-runtime` use `rockylinux:9-minimal`. Language builders (`java-builder`, `nodejs-builder`, `golang-builder`, `dotnet-builder`, `python-builder`) extend `localhost/base-builder:dev`, which provides OS updates, common utilities (`ca-certificates`, `curl`, `git`, `gzip`, `tar`, `unzip`, `xz`), `HOME=/opt/app-root`, `/opt/app-root/src`, `/tmp/src`, `/usr/libexec/s2i` (owned by `1001:0` with `g=u`), `WORKDIR /tmp/src`, `CMD ["/usr/libexec/s2i/usage"]`, and shared labels (`io.openshift.s2i.scripts-url`, `maintainer`). Language runtimes (`java-runtime`, `nodejs-runtime`, `golang-runtime`, `dotnet-runtime`, `python-runtime`) extend `localhost/base-runtime:dev`, which provides OS updates, `ca-certificates`, the `default` user (`UID 1001`, `GID 0`), `HOME=/opt/app-root`, `/opt/app-root/src`, `/usr/libexec/s2i` (`1001:0` with `g=u`), `WORKDIR /opt/app-root/src`, `CMD ["/usr/libexec/s2i/run"]`, and shared labels.
- **Separation of concerns**: Builders assemble from `/tmp/src` into `/opt/app-root/src` (`s2i/bin/assemble`); runtimes only start the app (`s2i/bin/run`). Never ship build tools (`mvn`, `gradle`, `javac`, `npm`, `npx`, `yarn`, `pnpm`, `corepack`, `go`, `gofmt`, `msbuild`, `nuget`, `csc`, `pip`, `pip3`, `pip3.14`, `gcc`, `g++`, `cc`, `make`, `git`, or the `.NET` SDK) in runtime images.
- **Security & layers**: Always run as `USER 1001` (never root) in language builder and runtime images, inheriting directory setup from `base-builder` / `base-runtime`, copying scripts via `COPY --chown=1001:0 ./s2i/bin/ /usr/libexec/s2i`, and running `chmod +x /usr/libexec/s2i/*`. Pass `--nodocs --setopt=install_weak_deps=0` to `microdnf` and combine `RUN` statements to keep layers small.
- **Metadata & scripts**: Include labels `io.k8s.description`, `io.openshift.s2i.scripts-url`, and `maintainer` (language builders and runtimes inherit the latter two from `base-builder` / `base-runtime` and override `io.k8s.description`). Runtime images also declare rebase compatibility labels (`io.builder-mono.runtime.os="rockylinux-9"` and `io.builder-mono.runtime.rebaseable="true"` in `base-runtime`, plus ABI-line `io.builder-mono.runtime.id` in each language runtime: `java-25`, `nodejs-24`, `golang`, `dotnet-10.0`, `python-3.14`) used by `scripts/rebase.py`. Place executable S2I scripts in `s2i/<image>/s2i/bin/` (`base-builder` and `base-runtime` only create `/usr/libexec/s2i`).
- **Tool versions**: Keep pinned versions in each image's `Dockerfile` rather than duplicating them in documentation.
- **Java**: Use Rocky OpenJDK 25 packages (`java-25-openjdk-devel` in builder, `java-25-openjdk-headless` in runtime). Install Maven (`/opt/maven`) and Gradle (`/opt/gradle`) from official binary distributions in the builder. Prefer `./mvnw` / `./gradlew` wrappers when present, falling back to those installed tools.
- **Node.js**: Install Node.js from the official Linux x64 binary distribution under `/usr/local` in both builder and runtime (install/enable `corepack` in builder for `yarn` and `pnpm`; strip package managers from runtime). Require exactly one lockfile (`package-lock.json`/`npm-shrinkwrap.json`, `yarn.lock`, or `pnpm-lock.yaml`) and use reproducible installs (`npm ci`, `yarn install --frozen-lockfile`/`--immutable`, `pnpm install --frozen-lockfile` — never `npm install`). Support Yarn Classic and Berry (`packageManager` pins the version). Runtime starts with plain `node` (`APP_MAIN` -> `package.json` `main` -> `server.js`/`index.js`/`app.js`/`dist/server.js`/`dist/index.js`).
- **Go**: Use Rocky's `golang` package in the builder. Require `go.mod`; download and verify modules (`go mod verify`) when `go.sum` exists. If a `Makefile` is present run `make build` (`MAKE_TARGET`) and copy `bin/app` (`MAKE_OUTPUT`); otherwise run `go build -trimpath -ldflags="-s -w"` on `GO_MAIN_PACKAGE` (default `.`). Default to static builds (`CGO_ENABLED=0`) and `GOTOOLCHAIN=local`. `RUN_TESTS=true` runs `make test` / `go test ./...` before building. Artifact is `/opt/app-root/src/app`; runtime `exec`s it directly (`APP_BINARY` overrides).
- **.NET**: Use Rocky's .NET 10 LTS packages (`dotnet-sdk-10.0` in builder; `aspnetcore-runtime-10.0` + `libicu` in runtime, no SDK). Builder auto-detects the application `.csproj`/`.fsproj` (`DOTNET_STARTUP_PROJECT` overrides), restores with `--locked-mode` when `packages.lock.json` exists, optionally runs `dotnet test` when `RUN_TESTS=true`, and publishes `Release` output (`DOTNET_CONFIGURATION`) into `/opt/app-root/src`. Runtime discovers the entrypoint DLL from `/opt/app-root/src/*.runtimeconfig.json` (`APP_DLL` overrides), listens on port `8080` (`ASPNETCORE_HTTP_PORTS`), and `exec`s `dotnet <app>.dll`.
- **Python**: Use Rocky's Python 3.14 packages (`python3.14`, `python3.14-devel`, `python3.14-pip`, `gcc`, `gcc-c++`, `make` in builder; `python3.14` only in runtime, no `pip` or compilers). Builder creates a `--without-pip` virtualenv at `/opt/app-root/venv`, installs dependencies from `requirements.txt` or `pyproject.toml` via builder's `pip --python`, optionally runs `pytest`/`unittest` when `RUN_TESTS=true`, and copies app sources to `/opt/app-root/src`. Runtime copies `/opt/app-root/venv` and `/opt/app-root/src`, runs `gunicorn`/`uvicorn` dual-stack (`[::]:${PORT}`) when `APP_MODULE` is set, or falls back to `APP_FILE` / `app.py`/`main.py`/`server.py`/`wsgi.py`.
- **Scope**: Modify and test one S2I image at a time. Prefer small, focused changes over broad rewrites.

## Test App Rules (`s2i-tests/`)

- Keep examples minimal, isolated (sparse-checkout friendly), and buildable without external secrets via their own two-stage `Dockerfile` (`localhost/<lang>-builder:dev` -> `localhost/<lang>-runtime:dev`).
- Configure non-default health paths via `S2I_TEST_HEALTH_PATH_<app>` in `s2i-tests/<app>/test-config.mk` (default `/health`):
  - Spring Boot (`spring-boot-{maven,gradle}`): `/actuator/health` (`{"status":"UP"}`) on port `8080`.
  - Quarkus (`quarkus-{maven,gradle}`): `/q/health` (status `UP`) on port `8080`.
  - Node.js (`nodejs-{npm,yarn,pnpm}`): dependency-free HTTP servers exposing `/health` (`{"status":"UP"}`) on port `8080`; commit lockfiles.
  - Go (`golang-{build,make}`): minimal `net/http` servers exposing `/healthz` (`{"status":"UP"}`) over HTTP on `8080` (`PORT`) and optional HTTPS on `8443` (`TLS_PORT`) when `KEYSTORE_P12` and `KEYSTORE_PASSWORD` (PKCS#12) are set.
  - .NET (`dotnet-aspnet`): minimal ASP.NET Core 10 app exposing `/health` (`{"status":"UP"}`) via `AddHealthChecks()`/`MapHealthChecks()` on port `8080` (`ASPNETCORE_HTTP_PORTS`), with xUnit tests.
  - Python (`python-flask`): minimal Python 3.14 Flask + Gunicorn app exposing `/health` (`{"status":"UP"}`) on port `8080` (`PORT`, `APP_MODULE=app:app`), with `unittest` tests.
- Keep Java test app wrapper scripts disabled (`mvnw.off`, `gradlew.off`) so tests exercise builder-installed Maven and Gradle.
- Never commit `node_modules/`, `target/`, `dist/`, `build/`, `.gradle/`, `obj/`, `.venv/`, `__pycache__/`, `upload/`, `Dockerfile.gen`, or compiled Go/C# binaries (`bin/`, `app`).

## Verification Workflow

Before finalizing any change:
1. Build modified images locally (`make build-base`, `make build-<lang>`, or `make build`).
2. Run the corresponding end-to-end test target (`make test-<lang>` or `make test-<app>`), which verifies:
   - Builder `assemble` succeeds and copies the artifact into the runtime image.
   - Final container runs as `UID 1001`.
   - Build tools are absent from the runtime image.
   - Configured health endpoint responds with status `UP`.
   - Test fails if the container cannot start (for example, host port conflict).
   - `make test-rebase` verifies runtime-layer rebasing via `scripts/rebase.py` without rebuilding the app and confirms cross-ABI rebases are rejected.
