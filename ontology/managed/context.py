"""Allowlisted offline managed image context, never a repository-wide copy.

An independent build executor supplies a separately approved image-input JSON
and its independently installed SHA256. This author supplies NO invented image
digests/package versions. This tool does not build/publish/deploy or qualify.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from managed_bootstrap import strict_json
from managed_packaging import ARTIFACT_GROUPS


WEB_FILES = (
    "package.json", "package-lock.json", "tsconfig.json", "vite.managed.config.ts",
    "managed/index.html", "managed/auth/redirect.html",
    "src/api.ts", "src/style.css", "src/FormFields.tsx", "src/DefinitionCreation.tsx",
    "src/DefinitionFields.tsx", "src/CatalogDetails.tsx", "src/Diagram.tsx",
    "src/pilot/api.ts", "src/pilot/auth.ts", "src/pilot/bridge.ts",
    "src/managed/api.ts", "src/managed/model.ts", "src/managed/main.tsx",
    "src/managed/protocol.ts", "src/managed/managed.css", "src/managed/DraftEditor.tsx",
    "src/managed/ManagedWorkspace.tsx", "src/managed/Inspection.tsx",
)
RUNTIME_FILES = tuple(sorted({p for members in ARTIFACT_GROUPS.values() for p in members}))
SOURCE_FILES = tuple(sorted(
    set(RUNTIME_FILES)
    | {"ontology/web/" + p for p in WEB_FILES}))
IMAGE_FIELDS = (
    "format", "node_image", "python_image", "uv_image", "driver_url",
    "driver_sha256", "unixodbc_version", "ca_certificates_version", "krb5_version",
    "build_id", "contract_fingerprint", "asset_manifest_sha256",
)


def _require(condition):
    if not condition:
        raise ValueError("managed-image-input-invalid")


def image_inputs(raw, approved_sha256):
    _require(re.fullmatch(r"[0-9a-f]{64}", approved_sha256) is not None
             and hashlib.sha256(raw).hexdigest() == approved_sha256)
    value = strict_json(raw, 16384)
    _require(type(value) is dict and set(value) == set(IMAGE_FIELDS)
             and all(type(v) is str for v in value.values())
             and value["format"] == "ontology-managed-image-inputs-v1")
    for key, prefix in (
        ("node_image", r"(?:docker\.io/library/)?node:24[0-9.]*-bookworm-slim"),
        ("python_image", r"(?:docker\.io/library/)?python:3\.13[0-9.]*-slim-bookworm"),
        ("uv_image", r"ghcr\.io/astral-sh/uv:[0-9.a-z-]+"),
    ):
        _require(re.fullmatch(prefix + r"@sha256:[0-9a-f]{64}", value[key]) is not None)
    _require(re.fullmatch(
        r"https://packages\.microsoft\.com/debian/12/prod/pool/main/m/msodbcsql18/"
        r"msodbcsql18_18\.[0-9.-]+_amd64\.deb", value["driver_url"]) is not None)
    for key in ("driver_sha256", "contract_fingerprint", "asset_manifest_sha256"):
        _require(re.fullmatch(r"[0-9a-f]{64}", value[key]) is not None)
    for key in ("unixodbc_version", "ca_certificates_version", "krb5_version"):
        _require(re.fullmatch(r"[0-9][A-Za-z0-9.+:~_-]{0,127}", value[key]) is not None)
    _require(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value["build_id"]) is not None)
    return value


def _read(root, relative):
    path = root / relative
    _require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents))
             and 0 < path.stat().st_size <= 16 * 1024 * 1024)
    raw = path.read_bytes()
    _require(0 < len(raw) <= 16 * 1024 * 1024)
    return raw


def write_context(*, repository_root, raw_image_inputs, approved_sha256, output):
    """Write deterministic tar containing ONLY explicit reviewed public closure."""
    root = repository_root
    _require(root.is_absolute() and root.is_dir()
             and not any(p.is_symlink() for p in (root, *root.parents)))
    inputs = image_inputs(raw_image_inputs, approved_sha256)
    output = Path(output)
    _require(output.is_absolute() and not output.exists()
             and output.parent.is_dir()
             and not any(p.is_symlink() for p in (output.parent, *output.parents)))
    with output.open("xb") as destination, tarfile.open(fileobj=destination, mode="w") as archive:
        def add(name, raw):
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(raw), 0o444, 0
            entry.uid, entry.gid = 0, 0
            archive.addfile(entry, io.BytesIO(raw))

        for relative in SOURCE_FILES:
            add(relative, _read(root, relative))
        for relative in RUNTIME_FILES:
            add("runtime/" + relative, _read(root, relative))
        # Public, independently pinned prerequisites only, never bundle/captures.
        add("ontology/managed/image-inputs.json", json.dumps(
            inputs, separators=(",", ":"), sort_keys=True).encode())
    return inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", required=True, type=Path)
    parser.add_argument("--image-inputs", required=True, type=Path)
    parser.add_argument("--approved-image-inputs-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    try:
        path = arguments.image_inputs
        _require(path.is_absolute() and path.is_file() and path.stat().st_size <= 16384
                 and not any(p.is_symlink() for p in (path, *path.parents)))
        write_context(
            repository_root=arguments.repository_root, raw_image_inputs=path.read_bytes(),
            approved_sha256=arguments.approved_image_inputs_sha256, output=arguments.output)
    except Exception:
        print("managed-context-failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
