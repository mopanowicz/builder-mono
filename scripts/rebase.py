#!/usr/bin/env python3
"""Prototype OCI runtime-image rebase tool for builder-mono images.

Replaces the lower runtime layers of an application image with layers from a
newer, ABI-compatible runtime image without rebuilding the application.

Uses standard OCI Image Layout (`podman save --format oci-dir` / `podman load`)
and requires only Python 3's standard library.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

LABEL_REBASEABLE = "io.builder-mono.runtime.rebaseable"
LABEL_RUNTIME_ID = "io.builder-mono.runtime.id"
LABEL_RUNTIME_OS = "io.builder-mono.runtime.os"
LABEL_BASE_NAME = "org.opencontainers.image.base.name"
LABEL_BASE_DIGEST = "org.opencontainers.image.base.digest"
LABEL_BASE_TOP_LAYER = "io.builder-mono.base.top-layer"
LABEL_BASE_LAYER_COUNT = "io.builder-mono.base.layer-count"
LABEL_REBASED_FROM = "io.builder-mono.rebased-from"
LABEL_REBASED_AT = "io.builder-mono.rebased-at"

OS_DRIFT_PREFIXES = (
    "var/lib/rpm/",
    "usr/lib/sysimage/rpm/",
    "etc/passwd",
    "etc/group",
    "etc/shadow",
)


class RebaseError(RuntimeError):
    """Raised when an image cannot be safely rebased."""


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        cmd,
        check=False,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RebaseError(f"Command failed ({result.returncode}): {' '.join(cmd)}\n{detail}")
    return result


def sha256_bytes(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def blob_path(oci_dir: Path, digest: str) -> Path:
    algo, hex_digest = digest.split(":", 1)
    return oci_dir / "blobs" / algo / hex_digest


def load_oci_image(engine: str, image_ref: str, dest_dir: Path) -> dict:
    run([engine, "save", "--format", "oci-dir", "-o", str(dest_dir), image_ref], capture=True)
    index = json.loads((dest_dir / "index.json").read_text(encoding="utf-8"))
    manifests = index.get("manifests", [])
    if not manifests:
        raise RebaseError(f"No manifest found in OCI layout for {image_ref}")

    manifest_desc = manifests[0]
    manifest_digest = manifest_desc["digest"]
    manifest = json.loads(blob_path(dest_dir, manifest_digest).read_text(encoding="utf-8"))

    # Unwrap nested OCI image index if present
    if "manifests" in manifest and "layers" not in manifest:
        manifest_desc = manifest["manifests"][0]
        manifest_digest = manifest_desc["digest"]
        manifest = json.loads(blob_path(dest_dir, manifest_digest).read_text(encoding="utf-8"))

    config_digest = manifest["config"]["digest"]
    config = json.loads(blob_path(dest_dir, config_digest).read_text(encoding="utf-8"))

    return {
        "ref": image_ref,
        "dir": dest_dir,
        "manifest_digest": manifest_digest,
        "manifest_media_type": manifest_desc.get(
            "mediaType", "application/vnd.oci.image.manifest.v1+json"
        ),
        "manifest": manifest,
        "config": config,
        "layers": manifest.get("layers", []),
        "diff_ids": config.get("rootfs", {}).get("diff_ids", []),
        "labels": (config.get("config") or {}).get("Labels") or {},
    }


def parse_env(env_list: list[str] | None) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for item in env_list or []:
        if "=" in item:
            k, v = item.split("=", 1)
            parsed[k] = v
    return parsed


def format_env(env_map: dict[str, str]) -> list[str]:
    return [f"{k}={v}" for k, v in env_map.items()]


def check_compatibility(app_img: dict, new_base: dict) -> None:
    app_labels = app_img["labels"]
    new_labels = new_base["labels"]

    if app_labels.get(LABEL_REBASEABLE) != "true":
        raise RebaseError(
            f"App image '{app_img['ref']}' does not declare {LABEL_REBASEABLE}=true"
        )
    if new_labels.get(LABEL_REBASEABLE) != "true":
        raise RebaseError(
            f"New base image '{new_base['ref']}' does not declare {LABEL_REBASEABLE}=true"
        )

    app_rt = app_labels.get(LABEL_RUNTIME_ID, "")
    new_rt = new_labels.get(LABEL_RUNTIME_ID, "")
    if not app_rt or not new_rt:
        raise RebaseError(
            f"Missing {LABEL_RUNTIME_ID} label (app={app_rt!r}, new_base={new_rt!r})"
        )
    if app_rt != new_rt:
        raise RebaseError(
            f"ABI mismatch: cannot rebase runtime '{app_rt}' onto '{new_rt}'"
        )

    app_os = app_labels.get(LABEL_RUNTIME_OS, "")
    new_os = new_labels.get(LABEL_RUNTIME_OS, "")
    if app_os and new_os and app_os != new_os:
        raise RebaseError(
            f"OS mismatch: cannot rebase '{app_os}' onto '{new_os}'"
        )


def find_split_index(app_img: dict, old_base: dict | None) -> int:
    app_diffs = app_img["diff_ids"]

    if old_base is not None:
        old_diffs = old_base["diff_ids"]
        if len(app_diffs) < len(old_diffs) or app_diffs[: len(old_diffs)] != old_diffs:
            raise RebaseError(
                f"App image '{app_img['ref']}' layers do not start with old base '{old_base['ref']}'"
            )
        return len(old_diffs)

    labels = app_img["labels"]
    top_layer = labels.get(LABEL_BASE_TOP_LAYER, "")
    layer_count_str = labels.get(LABEL_BASE_LAYER_COUNT, "")

    if layer_count_str:
        try:
            split = int(layer_count_str)
        except ValueError as exc:
            raise RebaseError(
                f"Invalid {LABEL_BASE_LAYER_COUNT}={layer_count_str!r}"
            ) from exc
        if split < 1 or split > len(app_diffs):
            raise RebaseError(
                f"{LABEL_BASE_LAYER_COUNT}={split} out of range (app has {len(app_diffs)} layers)"
            )
        if top_layer and app_diffs[split - 1] != top_layer:
            raise RebaseError(
                f"Base top layer mismatch at index {split - 1}: "
                f"expected {top_layer}, found {app_diffs[split - 1]}"
            )
        return split

    if top_layer:
        for idx in range(len(app_diffs) - 1, -1, -1):
            if app_diffs[idx] == top_layer:
                return idx + 1
        raise RebaseError(
            f"Base top layer {top_layer} (from {LABEL_BASE_TOP_LAYER}) not found in app image"
        )

    raise RebaseError(
        "Cannot determine base layer boundary: pass --old-base or stamp "
        f"{LABEL_BASE_LAYER_COUNT}/{LABEL_BASE_TOP_LAYER} on the app image"
    )


def check_upper_layers_for_os_drift(app_img: dict, split: int) -> None:
    for layer in app_img["layers"][split:]:
        path = blob_path(app_img["dir"], layer["digest"])
        with tarfile.open(path, "r:*") as tf:
            for member in tf.getmembers():
                normalized = member.name.lstrip("./")
                for forbidden in OS_DRIFT_PREFIXES:
                    if normalized == forbidden or normalized.startswith(forbidden):
                        raise RebaseError(
                            f"Upper application layer {layer['digest']} modifies OS state "
                            f"('{normalized}'). Rebase aborted (pass --allow-os-drift to override)."
                        )


def slice_upper_history(history: list[dict], split: int) -> list[dict]:
    """Return history entries that belong to layers after the first `split` non-empty layers."""
    seen = 0
    for idx, entry in enumerate(history):
        if not entry.get("empty_layer", False):
            seen += 1
            if seen == split:
                return history[idx + 1 :]
    return []


def build_rebased_config(
    app_img: dict,
    new_base: dict,
    old_base: dict | None,
    split: int,
    now_iso: str,
) -> dict:
    rebased = copy.deepcopy(new_base["config"])
    app_cfg = app_img["config"].get("config") or {}
    new_cfg = rebased.setdefault("config", {})
    old_cfg = (old_base["config"].get("config") or {}) if old_base else {}

    # RootFS diff_ids = new base layers + upper app layers
    rebased["rootfs"] = {
        "type": "layers",
        "diff_ids": list(new_base["diff_ids"]) + list(app_img["diff_ids"][split:]),
    }

    # History must keep non-empty entry count equal to len(diff_ids)
    new_history = copy.deepcopy(new_base["config"].get("history") or [])
    upper_history = copy.deepcopy(
        slice_upper_history(app_img["config"].get("history") or [], split)
    )
    upper_history.append(
        {
            "created": now_iso,
            "created_by": f"rebase.py --new-base {new_base['ref']}",
            "empty_layer": True,
        }
    )
    rebased["history"] = new_history + upper_history
    rebased["created"] = now_iso

    # Merge Env: start from new_base, preserve app-specific additions/overrides
    new_env = parse_env(new_cfg.get("Env"))
    app_env = parse_env(app_cfg.get("Env"))
    if old_base is not None:
        old_env = parse_env(old_cfg.get("Env"))
        for k, v in app_env.items():
            if old_env.get(k) != v:
                new_env[k] = v
    else:
        for k, v in app_env.items():
            if k not in new_env:
                new_env[k] = v
    new_cfg["Env"] = format_env(new_env)

    # Merge Labels: new_base runtime labels win, app-specific labels preserved, OCI base metadata updated
    merged_labels = dict(new_cfg.get("Labels") or {})
    app_labels = dict(app_cfg.get("Labels") or {})
    if old_base is not None:
        old_labels = dict(old_cfg.get("Labels") or {})
        for k, v in app_labels.items():
            if old_labels.get(k) != v:
                merged_labels[k] = v
    else:
        for k, v in app_labels.items():
            if k not in merged_labels:
                merged_labels[k] = v

    merged_labels[LABEL_BASE_NAME] = new_base["ref"]
    merged_labels[LABEL_BASE_DIGEST] = new_base["manifest_digest"]
    merged_labels[LABEL_BASE_TOP_LAYER] = new_base["diff_ids"][-1]
    merged_labels[LABEL_BASE_LAYER_COUNT] = str(len(new_base["diff_ids"]))
    merged_labels[LABEL_REBASED_FROM] = app_img["ref"]
    merged_labels[LABEL_REBASED_AT] = now_iso
    new_cfg["Labels"] = merged_labels

    # Preserve app runtime settings if explicitly defined on app image
    for field in ("Cmd", "Entrypoint", "WorkingDir", "User"):
        if app_cfg.get(field):
            new_cfg[field] = copy.deepcopy(app_cfg[field])
    if app_cfg.get("ExposedPorts"):
        ports = dict(new_cfg.get("ExposedPorts") or {})
        ports.update(app_cfg["ExposedPorts"])
        new_cfg["ExposedPorts"] = ports

    return rebased


def copy_or_link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write_oci_archive(
    out_dir: Path,
    archive_path: Path,
    new_base: dict,
    app_img: dict,
    split: int,
    rebased_config: dict,
    output_ref: str,
) -> tuple[str, int, int]:
    blobs_dir = out_dir / "blobs" / "sha256"
    blobs_dir.mkdir(parents=True, exist_ok=True)

    # Copy base layers from new_base and upper layers from app_img
    combined_layers: list[dict] = []
    for layer in new_base["layers"]:
        src = blob_path(new_base["dir"], layer["digest"])
        dst = blob_path(out_dir, layer["digest"])
        copy_or_link(src, dst)
        combined_layers.append(copy.deepcopy(layer))

    upper_layers = app_img["layers"][split:]
    for layer in upper_layers:
        src = blob_path(app_img["dir"], layer["digest"])
        dst = blob_path(out_dir, layer["digest"])
        copy_or_link(src, dst)
        combined_layers.append(copy.deepcopy(layer))

    # Write rebased config blob
    config_bytes = json.dumps(rebased_config, separators=(",", ":")).encode("utf-8")
    config_digest = sha256_bytes(config_bytes)
    blob_path(out_dir, config_digest).write_bytes(config_bytes)

    # Write rebased manifest blob
    manifest = {
        "schemaVersion": 2,
        "mediaType": new_base["manifest"].get(
            "mediaType", "application/vnd.oci.image.manifest.v1+json"
        ),
        "config": {
            "mediaType": new_base["manifest"]["config"].get(
                "mediaType", "application/vnd.oci.image.config.v1+json"
            ),
            "digest": config_digest,
            "size": len(config_bytes),
        },
        "layers": combined_layers,
    }
    manifest_bytes = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
    manifest_digest = sha256_bytes(manifest_bytes)
    blob_path(out_dir, manifest_digest).write_bytes(manifest_bytes)

    # Write oci-layout and index.json
    (out_dir / "oci-layout").write_text(
        json.dumps({"imageLayoutVersion": "1.0.0"}), encoding="utf-8"
    )
    index = {
        "schemaVersion": 2,
        "manifests": [
            {
                "mediaType": manifest["mediaType"],
                "digest": manifest_digest,
                "size": len(manifest_bytes),
                "annotations": {
                    "org.opencontainers.image.ref.name": output_ref,
                },
            }
        ],
    }
    (out_dir / "index.json").write_text(json.dumps(index), encoding="utf-8")

    # Package as oci-archive for `podman load`
    with tarfile.open(archive_path, "w") as tf:
        for item in sorted(out_dir.iterdir()):
            tf.add(item, arcname=item.name)

    return manifest_digest, len(new_base["layers"]), len(upper_layers)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Rebase an application image onto a newer ABI-compatible runtime image."
    )
    parser.add_argument("app_image", help="Source application image reference to rebase")
    parser.add_argument("--new-base", required=True, help="Target runtime image reference")
    parser.add_argument(
        "--old-base",
        help="Original runtime image reference (optional if base labels are present on app_image)",
    )
    parser.add_argument(
        "-o", "--output", required=True, help="Output image reference for the rebased image"
    )
    parser.add_argument(
        "--engine",
        default=os.environ.get("CONTAINER_ENGINE")
        or ("podman" if shutil.which("podman") else "docker"),
        help="Container engine CLI (default: podman if available, else docker)",
    )
    parser.add_argument(
        "--allow-os-drift",
        action="store_true",
        help="Skip check ensuring upper application layers did not modify OS/RPM state",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with tempfile.TemporaryDirectory(prefix="builder-mono-rebase-") as tmp:
        tmp_path = Path(tmp)
        print(f"---> Exporting {args.app_image} and {args.new_base}")
        app_img = load_oci_image(args.engine, args.app_image, tmp_path / "app")
        new_base = load_oci_image(args.engine, args.new_base, tmp_path / "new-base")
        old_base = (
            load_oci_image(args.engine, args.old_base, tmp_path / "old-base")
            if args.old_base
            else None
        )

        check_compatibility(app_img, new_base)
        split = find_split_index(app_img, old_base)
        if not args.allow_os_drift:
            check_upper_layers_for_os_drift(app_img, split)

        rebased_config = build_rebased_config(app_img, new_base, old_base, split, now_iso)
        archive_path = tmp_path / "rebased.oci.tar"
        manifest_digest, base_layers_n, app_layers_n = write_oci_archive(
            tmp_path / "out",
            archive_path,
            new_base,
            app_img,
            split,
            rebased_config,
            args.output,
        )

        print(
            f"---> Rebased {args.app_image} onto {args.new_base} "
            f"(replaced {split} base layers -> {base_layers_n}, kept {app_layers_n} app layers)"
        )
        run([args.engine, "load", "-i", str(archive_path)], capture=True)
        print(f"---> Loaded {args.output} ({manifest_digest})")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except RebaseError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)
