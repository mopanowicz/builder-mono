CONTAINER_ENGINE ?= $(shell command -v podman 2>/dev/null || echo docker)
JAVA_TEST_APPS   := spring-boot-maven spring-boot-gradle quarkus-maven quarkus-gradle
NODEJS_TEST_APPS := nodejs-npm nodejs-yarn nodejs-pnpm
GOLANG_TEST_APPS := golang-build golang-make
DOTNET_TEST_APPS := dotnet-aspnet
PYTHON_TEST_APPS := python-flask python-flask-uv

# Each test app may define S2I_TEST_HEALTH_PATH_<app> in this file.
-include $(wildcard s2i-tests/*/test-config.mk)

JAVA_TESTS   := $(addprefix test-,$(JAVA_TEST_APPS))
NODEJS_TESTS := $(addprefix test-,$(NODEJS_TEST_APPS))
GOLANG_TESTS := $(addprefix test-,$(GOLANG_TEST_APPS))
DOTNET_TESTS := $(addprefix test-,$(DOTNET_TEST_APPS))
PYTHON_TESTS := $(addprefix test-,$(PYTHON_TEST_APPS))

.PHONY: build build-base build-java build-nodejs build-golang build-dotnet build-python test test-java test-nodejs test-golang test-dotnet test-python test-rebase clean $(JAVA_TESTS) $(NODEJS_TESTS) $(GOLANG_TESTS) $(DOTNET_TESTS) $(PYTHON_TESTS)
.NOTPARALLEL:

build: build-base build-java build-nodejs build-golang build-dotnet build-python

build-base:
	$(CONTAINER_ENGINE) build -t localhost/base-builder:dev -f s2i/base-builder/Dockerfile s2i/base-builder/
	$(CONTAINER_ENGINE) build -t localhost/base-runtime:dev -f s2i/base-runtime/Dockerfile s2i/base-runtime/

build-java: build-base
	$(CONTAINER_ENGINE) build -t localhost/java-builder:dev -f s2i/java-builder/Dockerfile s2i/java-builder/
	$(CONTAINER_ENGINE) build -t localhost/java-runtime:dev -f s2i/java-runtime/Dockerfile s2i/java-runtime/

build-nodejs: build-base
	$(CONTAINER_ENGINE) build -t localhost/nodejs-builder:dev -f s2i/nodejs-builder/Dockerfile s2i/nodejs-builder/
	$(CONTAINER_ENGINE) build -t localhost/nodejs-runtime:dev -f s2i/nodejs-runtime/Dockerfile s2i/nodejs-runtime/

build-golang: build-base
	$(CONTAINER_ENGINE) build -t localhost/golang-builder:dev -f s2i/golang-builder/Dockerfile s2i/golang-builder/
	$(CONTAINER_ENGINE) build -t localhost/golang-runtime:dev -f s2i/golang-runtime/Dockerfile s2i/golang-runtime/

build-dotnet: build-base
	$(CONTAINER_ENGINE) build -t localhost/dotnet-builder:dev -f s2i/dotnet-builder/Dockerfile s2i/dotnet-builder/
	$(CONTAINER_ENGINE) build -t localhost/dotnet-runtime:dev -f s2i/dotnet-runtime/Dockerfile s2i/dotnet-runtime/

build-python: build-base
	$(CONTAINER_ENGINE) build -t localhost/python-builder:dev -f s2i/python-builder/Dockerfile s2i/python-builder/
	$(CONTAINER_ENGINE) build -t localhost/python-runtime:dev -f s2i/python-runtime/Dockerfile s2i/python-runtime/

# Multi-stage Dockerfile end-to-end test: builder -> runtime build, UID 1001, no build tools, HTTP healthcheck
# $(1)=app  $(2)=port  $(3)=health path  $(4)=forbidden tools
define S2I_TEST
	@echo "===> [1/4] Building image for $(1) (s2i-tests/$(1)/Dockerfile)"
	@set -e; \
	base_img=$$(awk '/^FROM / {img=$$2} END {print img}' s2i-tests/$(1)/Dockerfile); \
	base_digest=$$($(CONTAINER_ENGINE) inspect --format '{{.Id}}' "$$base_img"); \
	base_digest="sha256:$${base_digest#sha256:}"; \
	base_layers=$$($(CONTAINER_ENGINE) inspect --format '{{range .RootFS.Layers}}{{println .}}{{end}}' "$$base_img" | awk 'NF'); \
	base_count=$$(printf '%s\n' "$$base_layers" | wc -l); \
	base_top=$$(printf '%s\n' "$$base_layers" | tail -n 1); \
	$(CONTAINER_ENGINE) build -t localhost/$(1)-test:dev \
		--label "org.opencontainers.image.base.name=$$base_img" \
		--label "org.opencontainers.image.base.digest=$$base_digest" \
		--label "io.builder-mono.base.top-layer=$$base_top" \
		--label "io.builder-mono.base.layer-count=$$base_count" \
		-f s2i-tests/$(1)/Dockerfile s2i-tests/$(1)/
	@echo "===> [2/4] Verifying non-root execution (UID 1001)"
	@test "$$($(CONTAINER_ENGINE) run --rm --entrypoint id localhost/$(1)-test:dev -u)" = "1001"
	@echo "===> [3/4] Verifying no build tools in runtime image ($(4))"
	@if $(CONTAINER_ENGINE) run --rm --entrypoint sh localhost/$(1)-test:dev -c 'for t in $(4); do command -v "$$t" && exit 0; done; exit 1'; then \
		echo "ERROR: Build tool found in runtime image"; \
		exit 1; \
	fi
	@echo "===> [4/4] Verifying HTTP response on http://localhost:$(2)$(3)"
	@cid=$$($(CONTAINER_ENGINE) run -d -p $(2):$(2) localhost/$(1)-test:dev) || { echo "ERROR: Failed to start container (is port $(2) already in use?)"; exit 1; }; \
	trap "$(CONTAINER_ENGINE) rm -f $$cid >/dev/null 2>&1 || true" EXIT; \
	echo "Waiting for the container to become ready..."; \
	if ! curl -fsS --retry 15 --retry-delay 1 --retry-all-errors http://localhost:$(2)$(3) 2>/dev/null | grep -Eq '"status"[[:space:]]*:[[:space:]]*"UP"'; then \
		echo "ERROR: Health check failed. Container logs:"; \
		$(CONTAINER_ENGINE) logs $$cid; \
		exit 1; \
	fi
	@echo "===> PASS: $(1)"
endef

$(JAVA_TESTS): test-%: build-java
	$(call S2I_TEST,$*,8080,$(or $(S2I_TEST_HEALTH_PATH_$*),/health),mvn gradle javac)

$(NODEJS_TESTS): test-%: build-nodejs
	$(call S2I_TEST,$*,8080,$(or $(S2I_TEST_HEALTH_PATH_$*),/health),npm npx yarn pnpm corepack gcc g++ make)

$(GOLANG_TESTS): test-%: build-golang
	$(call S2I_TEST,$*,8080,$(or $(S2I_TEST_HEALTH_PATH_$*),/health),go gofmt gcc g++ cc make git)

$(DOTNET_TESTS): test-%: build-dotnet
	$(call S2I_TEST,$*,8080,$(or $(S2I_TEST_HEALTH_PATH_$*),/health),msbuild nuget csc gcc g++ cc make git)

$(PYTHON_TESTS): test-%: build-python
	$(call S2I_TEST,$*,8080,$(or $(S2I_TEST_HEALTH_PATH_$*),/health),pip pip3 pip3.14 uv uvx pytest gcc g++ cc make git)

test-java: $(JAVA_TESTS)

test-nodejs: $(NODEJS_TESTS)

test-golang: $(GOLANG_TESTS)

test-dotnet: $(DOTNET_TESTS)

test-python: $(PYTHON_TESTS)

test-rebase: test-golang-build build-python
	@set -e; \
	cid=""; \
	cleanup() { \
		[ -n "$$cid" ] && $(CONTAINER_ENGINE) rm -f "$$cid" >/dev/null 2>&1 || true; \
		$(CONTAINER_ENGINE) rmi -f localhost/golang-runtime:patched localhost/golang-build-rebased:dev >/dev/null 2>&1 || true; \
	}; \
	trap cleanup EXIT; \
	echo "===> [1/4] Creating simulated patched runtime image (localhost/golang-runtime:patched)"; \
	printf 'FROM localhost/golang-runtime:dev\nUSER 0\nRUN echo "security-patch-1" > /etc/rebase-marker\nLABEL io.builder-mono.runtime.patch="demo-1"\nUSER 1001\n' | \
		$(CONTAINER_ENGINE) build -q -t localhost/golang-runtime:patched -f - . >/dev/null; \
	echo "===> [2/4] Rebasing localhost/golang-build-test:dev onto localhost/golang-runtime:patched (without rebuilding app)"; \
	./scripts/rebase.py localhost/golang-build-test:dev \
		--new-base localhost/golang-runtime:patched \
		--output localhost/golang-build-rebased:dev \
		--engine $(CONTAINER_ENGINE); \
	echo "===> [3/4] Verifying patched base layer, UID 1001, and HTTP healthcheck on rebased image"; \
	test "$$($(CONTAINER_ENGINE) run --rm --entrypoint cat localhost/golang-build-rebased:dev /etc/rebase-marker)" = "security-patch-1"; \
	test "$$($(CONTAINER_ENGINE) inspect --format '{{index .Config.Labels "io.builder-mono.runtime.patch"}}' localhost/golang-build-rebased:dev)" = "demo-1"; \
	test "$$($(CONTAINER_ENGINE) run --rm --entrypoint id localhost/golang-build-rebased:dev -u)" = "1001"; \
	cid=$$($(CONTAINER_ENGINE) run -d -p 8080:8080 localhost/golang-build-rebased:dev) || { echo "ERROR: Failed to start rebased container"; exit 1; }; \
	if ! curl -fsS --retry 15 --retry-delay 1 --retry-all-errors http://localhost:8080/healthz 2>/dev/null | grep -Eq '"status"[[:space:]]*:[[:space:]]*"UP"'; then \
		echo "ERROR: Rebased container health check failed"; \
		$(CONTAINER_ENGINE) logs "$$cid"; \
		exit 1; \
	fi; \
	echo "===> [4/4] Verifying ABI mismatch guard rejects rebasing golang onto python-3.14"; \
	if ./scripts/rebase.py localhost/golang-build-test:dev --new-base localhost/python-runtime:dev --output localhost/golang-build-rebased:dev --engine $(CONTAINER_ENGINE) >/dev/null 2>&1; then \
		echo "ERROR: Expected ABI mismatch to fail"; \
		exit 1; \
	fi; \
	echo "===> PASS: rebase"

test: test-java test-nodejs test-golang test-dotnet test-python test-rebase

clean:
	-$(CONTAINER_ENGINE) rmi $(patsubst %,localhost/%-test:dev,$(JAVA_TEST_APPS) $(NODEJS_TEST_APPS) $(GOLANG_TEST_APPS) $(DOTNET_TEST_APPS) $(PYTHON_TEST_APPS)) 2>/dev/null || true
