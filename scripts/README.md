# scripts

Helper scripts for working with `builder-mono` images.

## `rebase.py`

A dependency-free Python 3 prototype that rebases an application image onto a
newer, ABI-compatible runtime image **without rebuilding the application**.

It exports images to local OCI Image Layouts (`podman save --format oci-dir`),
replaces the lower runtime layers with the layers from `--new-base`, merges the
OCI image config (preserving app-specific `Env`, `Labels`, `Cmd`, `User`, and
`ExposedPorts`), and loads the resulting image back into local container
storage (`podman load`).

### Requirements

- Python 3 (standard library only, no third-party packages)
- `podman` (default) or `docker` (selectable via `--engine` or `CONTAINER_ENGINE`)

### Usage

```bash
./scripts/rebase.py <app_image> --new-base <new_runtime_image> -o <output_image> [options]
```

| Argument / Option | Required | Description |
| --- | --- | --- |
| `app_image` | Yes | Source application image reference to rebase. |
| `--new-base <ref>` | Yes | Target runtime image reference (must match `io.builder-mono.runtime.id`). |
| `-o`, `--output <ref>` | Yes | Tag/reference for the newly created rebased image. |
| `--old-base <ref>` | No | Original runtime image reference. Required only if `app_image` does not have `io.builder-mono.base.layer-count` / `io.builder-mono.base.top-layer` labels. |
| `--engine <bin>` | No | Container CLI to use (`CONTAINER_ENGINE`, or `podman` if available, else `docker`). |
| `--allow-os-drift` | No | Skip the guard that rejects upper app layers modifying OS/RPM state. |

### Label Contract

**Runtime images** (`s2i/base-runtime` and `s2i/<lang>-runtime`) declare:

| Label | Example | Purpose |
| --- | --- | --- |
| `io.builder-mono.runtime.rebaseable` | `true` | Marks the image as safe for layer rebasing. |
| `io.builder-mono.runtime.os` | `rockylinux-9` | Prevents rebasing across incompatible base OS lines. |
| `io.builder-mono.runtime.id` | `java-25`, `nodejs-24`, `golang`, `dotnet-10.0`, `python-3.14` | Enforces ABI compatibility between old and new runtime images. |

**Application images** built via `Makefile` (`make test-*`) are also stamped with:

| Label | Purpose |
| --- | --- |
| `org.opencontainers.image.base.name` | Runtime image reference used at build time. |
| `org.opencontainers.image.base.digest` | Runtime image digest used at build time. |
| `io.builder-mono.base.layer-count` | Number of layers belonging to the runtime base. |
| `io.builder-mono.base.top-layer` | Uncompressed `diff_id` of the top runtime layer (cross-checked against `layer-count`). |

After a successful rebase, `rebase.py` updates all four base labels above to
point to `--new-base` and adds `io.builder-mono.rebased-from` and
`io.builder-mono.rebased-at`.

### Examples

#### 1. Rebase an image stamped with base labels (no `--old-base` needed)

```bash
# Build an app image with base metadata stamped (e.g., via Makefile)
make test-golang-build

# Rebase onto a newly patched runtime image
./scripts/rebase.py localhost/golang-build-test:dev \
  --new-base localhost/golang-runtime:patched \
  --output localhost/golang-build-rebased:dev
```

#### 2. Rebase an image built manually (pass `--old-base` explicitly)

If the app image was built directly with `podman build` without stamping
`io.builder-mono.base.*` labels, pass the exact runtime image it was built on:

```bash
./scripts/rebase.py localhost/my-app:1.0 \
  --old-base localhost/java-runtime:25-old \
  --new-base localhost/java-runtime:25-new \
  --output localhost/my-app:1.0-rebased
```

#### 3. Run the automated end-to-end verification

```bash
make test-rebase
```

This creates a simulated patched `golang-runtime:patched`, rebases
`golang-build-test:dev` onto it without recompiling the Go app, verifies the
patched file, label, `UID 1001`, and `/healthz` response, and confirms that
cross-ABI rebasing (`golang` -> `python-3.14`) is rejected.

### Safety Checks & Prototype Scope

- **ABI & OS guard**: Rebasing fails if `io.builder-mono.runtime.rebaseable` is
  not `true`, or if `io.builder-mono.runtime.id` / `io.builder-mono.runtime.os`
  differ between the app image and `--new-base`.
- **OS-drift guard**: Rebasing fails if any upper application layer modifies
  `/var/lib/rpm/`, `/usr/lib/sysimage/rpm/`, `/etc/passwd`, `/etc/group`, or
  `/etc/shadow` (which happens if a stage-2 `Dockerfile` runs `microdnf`
  instead of only copying built artifacts).
- **Local vs. registry rebase**: `rebase.py` operates on local container
  storage. For remote registry-to-registry rebasing in CI/CD without exporting
  blobs locally, the same label contract can be used directly with
  `crane rebase`.
