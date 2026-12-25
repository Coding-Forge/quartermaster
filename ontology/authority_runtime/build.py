"""Standard-library-only offline allowlist builder. Never installs or probes.

The explicit inventory profile is an input assertion. Even `observed` records
require independent reconciliation; this builder does not inspect a native
runtime, credentials, trust integration, cached wheel contents or live services.
"""

import argparse
import hashlib
import io
import json
import os
import re
import stat
import sys
import tomllib
import zipfile
from pathlib import Path
from urllib.parse import urlsplit


RUNTIME = ("__init__", "__main__", "config", "assembly", "custody", "launcher")
FOUNDATION = ("__init__", "api", "config", "contracts", "custody", "provider",
              "transports", "verification")
INVENTORY = tuple(
    f"{package}/{module}.py"
    for package, modules in (("authority_runtime", RUNTIME), ("authority_foundation", FOUNDATION))
    for module in modules
)
SHIM = b"from authority_runtime.__main__ import main\nraise SystemExit(main())\n"
HASH = re.compile(r"[0-9a-f]{64}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
VERSION = re.compile(r"[0-9][A-Za-z0-9.+_-]{0,63}")


class BuildFailure(Exception):
    pass


def need(condition):
    if not condition:
        raise BuildFailure("build-input-refused")


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(values):
    result = {}
    for key, value in values:
        need(key not in result)
        result[key] = value
    return result


def read(path: Path, limit: int) -> bytes:
    """Bounded stable no-follow reads, including every ancestor component."""
    need(path.is_absolute() and ".." not in path.parts)
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=directory)
            os.close(directory)
            directory = following
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and 0 < before.st_size <= limit)
            raw = bytearray()
            while len(raw) <= limit:
                chunk = os.read(fd, min(16384, limit + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
            after = os.fstat(fd)
            current = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
            stable = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mode,
                                s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)
            need(stable(before) == stable(after) == stable(current)
                 and len(raw) == before.st_size)
            return bytes(raw)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def json_input(raw):
    def refuse(_):
        raise BuildFailure("build-input-refused")

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=refuse)

    def walk(item, depth=0):
        need(depth <= 12)
        if isinstance(item, dict):
            need(len(item) <= 128)
            for key, child in item.items():
                walk(key, depth + 1)
                walk(child, depth + 1)
        elif isinstance(item, list):
            need(len(item) <= 128)
            for child in item:
                walk(child, depth + 1)
        elif isinstance(item, str):
            need(len(item) <= 1024)
        else:
            need(item is None or type(item) in (int, bool))

    walk(value)
    return value


def record(item, fields):
    need(isinstance(item, dict) and set(item) == set(fields))


def fact(item, *, named=False):
    record(item, ("name", "version", "sha256") if named else ("version", "sha256"))
    need(VERSION.fullmatch(item["version"]) is not None
         and HASH.fullmatch(item["sha256"]) is not None)
    if named:
        need(NAME.fullmatch(item["name"]) is not None)


def profile_input(raw):
    """Closed path-free inventory schema, with explicit synthetic/observed status."""
    profile = json_input(raw)
    record(profile, ("format", "evidence", "target", "python", "unixodbc", "odbc_driver",
                     "native_libraries", "ca_bundle", "python_artifacts"))
    need(profile["format"] == "authority-witness-runtime-profile-1"
         and profile["evidence"] in ("synthetic", "observed"))
    need(profile["target"] == {"os": "linux", "architecture": "x86_64",
                               "implementation": "CPython"})
    fact(profile["python"])
    need(re.fullmatch(r"3\.13\.\d+", profile["python"]["version"]) is not None)
    fact(profile["unixodbc"])
    fact(profile["odbc_driver"], named=True)
    need(profile["odbc_driver"]["name"] == "msodbcsql18"
         and profile["odbc_driver"]["version"].startswith("18."))
    fact(profile["ca_bundle"], named=True)
    libraries = profile["native_libraries"]
    need(isinstance(libraries, list) and 1 <= len(libraries) <= 64)
    for item in libraries:
        fact(item, named=True)
    need(len({item["name"] for item in libraries}) == len(libraries))
    artifacts = profile["python_artifacts"]
    need(isinstance(artifacts, list) and 1 <= len(artifacts) <= 64)
    for item in artifacts:
        record(item, ("name", "version", "filename", "sha256"))
        need(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item["name"]) is not None
             and VERSION.fullmatch(item["version"]) is not None
             and re.fullmatch(r"[A-Za-z0-9_.+-]+\.whl", item["filename"]) is not None
             and HASH.fullmatch(item["sha256"]) is not None)
    need(len({item["name"] for item in artifacts}) == len(artifacts))
    return profile


def marker_applies(marker: str, python_version: str) -> bool:
    """Finite reviewed target markers; a new marker requires builder review."""
    if not marker:
        return True
    match = re.fullmatch(
        r"(python_full_version|platform_python_implementation|implementation_name|sys_platform)"
        r" (==|!=|<|>=) '([A-Za-z0-9.]+)'", marker)
    need(match is not None)
    key, operator, rhs = match.groups()
    lhs = {"python_full_version": python_version, "platform_python_implementation": "CPython",
           "implementation_name": "cpython", "sys_platform": "linux"}[key]
    if key == "python_full_version":
        lhs, rhs = tuple(map(int, lhs.split("."))), tuple(map(int, rhs.split(".")))
    if operator == "==":
        return lhs == rhs
    if operator == "!=":
        return lhs != rhs
    if operator == "<":
        return lhs < rhs
    return lhs >= rhs


def dependencies(lock, profile):
    """Derive only foundation+runtime and their selected lock edges/extras."""
    packages = {}
    for item in lock["package"]:
        need(item["name"] not in packages)  # Ambiguous lock forks require review.
        packages[item["name"]] = item
    project = packages["quartermaster-ontology"]
    selected = {}
    pending = []
    for extra in ("authority-foundation", "authority-runtime"):
        pending.extend(project["optional-dependencies"][extra])
    visited = set()
    while pending:
        edge = pending.pop()
        need(set(edge) <= {"name", "extra", "marker"})
        if not marker_applies(edge.get("marker", ""), profile["python"]["version"]):
            continue
        name = edge["name"]
        extras = tuple(sorted(edge.get("extra", [])))
        if (name, extras) in visited:
            continue
        visited.add((name, extras))
        item = packages[name]
        need(set(item["source"]) == {"registry"})
        selected[name] = item
        pending.extend(item.get("dependencies", []))
        for extra in extras:
            pending.extend(item["optional-dependencies"][extra])
    supplied = {item["name"]: item for item in profile["python_artifacts"]}
    need(set(supplied) == set(selected))
    lines = ["# Preprovision offline only; wheel hashes selected from ontology/uv.lock.",
             "# Never resolve, install, download or compile at application startup.",
             "--only-binary=:all:", "--require-hashes"]
    facts = []
    for name in sorted(selected):
        item, supplied_item = selected[name], supplied[name]
        need(item["version"] == supplied_item["version"])
        permitted = []
        for wheel in item.get("wheels", []):
            filename = urlsplit(wheel["url"]).path.rsplit("/", 1)[-1]
            need(wheel["hash"].startswith("sha256:"))
            wheel_hash = wheel["hash"][7:]
            need(HASH.fullmatch(wheel_hash) is not None)
            if filename == supplied_item["filename"] and wheel_hash == supplied_item["sha256"]:
                # This is a conservative target filter, not an installer/tag resolver.
                tags = filename[:-4].rsplit("-", 3)[1:]
                need(len(tags) == 3)
                py, abi, platform = tags
                pure = platform == "any" and abi == "none" and "py3" in py.split(".")
                native = ("manylinux" in platform and "x86_64" in platform
                          and (py == "cp313" and abi == "cp313"
                               or re.fullmatch(r"cp3(?:[2-9]|1[0-3])", py) is not None
                               and abi == "abi3"))
                need(pure or native)
                permitted.append(wheel_hash)
        need(len(permitted) == 1)
        lines.append(f"{name}=={item['version']} --hash=sha256:{permitted[0]}")
        facts.append({"name": name, "version": item["version"],
                      "filename": supplied_item["filename"], "sha256": permitted[0]})
    return ("\n".join(lines) + "\n").encode("ascii"), facts


def deployment_example():
    base = "/approved/witness-input"
    ref = lambda name: {"path": base + "/" + name}
    public = lambda name: {"reference": name + "-v1", "pem": ref(name + ".pem"),
                            "sha256": "0" * 64}
    client = lambda name, number: {
        "tenant_id": "00000000-0000-0000-0000-000000000001",
        "client_id": f"00000000-0000-0000-0000-{number:012d}",
        "certificate": ref(name + "-certificate.pem"), "private_key": ref(name + "-key.pem"),
        "certificate_sha256": "0" * 64,
    }
    return {
        "format": "authority-witness-deployment-1", "mode": "established",
        "root_manifest": ref("root.json"), "retained_root_hash": ref("retained-root.sha256"),
        "signing_public_key": public("checkpoint"),
        "approval_public_keys": {"security-approver": public("security"),
                                 "records-approver": public("records")},
        "human_signing_keys": [{"kid": "synthetic-human-v1", "pem": ref("human.pem"),
                                "sha256": "0" * 64}],
        "obo_client": client("obo", 2), "witness_client": client("witness", 3),
        "retained_genesis": ref("retained-genesis.json"),
        "latch": "/approved/witness-state/launch.latch",
        "audit": "/approved/witness-state/audit.jsonl",
        "tls": {"certificate_chain": ref("tls-chain.pem"), "private_key": ref("tls-key.pem"),
                "ca_bundle": ref("ca-bundle.pem"), "certificate_der_sha256": "0" * 64,
                "bind_ip": "127.0.0.1", "port": 8443},
        "trust_adapter": "platform-custody-v1",
    }


PREREQUISITES = b"""Authority witness: package construction is not launch authorization.
This Python ZIP is NOT self-contained. Preprovision the recorded CPython 3.13
Linux x86-64 patch, exact hash-locked wheels, unixODBC, Microsoft ODBC Driver 18,
complete native shared-library closure and approved outbound CA trust.
No install, index access, native compilation, probes or service launch occur here.
The deployment example is synthetic/path-only and cannot approve root or keys.
The production platform-custody-v1 adapter is reserved and unavailable.
Missing integrations: authenticated current build/root/approval/human/exact-version
keys, qualified SYSTEM clock, cross-host/process-death launch exclusion, idle
ingress quarantine and independent genesis retention. Owners must supply a
reviewed integration addendum before any production adapter registration.
Direct ASGI TLS and exact bare Host remain mandatory; ordinary App Service TLS
termination/injected headers and automatic restarts are not qualified.
Dedicated protected mounts and durable 0700 state parents, preprovisioned 0600
audit and absent persistent latch are prerequisites, never launch permission.
Never delete/reset a latch, seed genesis, execute journal DDL or infer authority
from local hashes. No approval/checkpoint signing private key belongs here.
Synthetic profiles prove packaging behavior only. Observed profile input is an
external inventory assertion; independent reconciliation with approved cached
artifacts/native host remains required. This builder supplies no such evidence.
Package-complete/launch-blocked is a later independently evidenced release
milestone, not an operational service or a result claimed by running this builder.
"""


def output_directory(path):
    need(path.is_absolute() and ".." not in path.parts)
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = following
        info = os.fstat(fd)
        need(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
        return fd
    except BaseException:
        os.close(fd)
        raise


def build(*, runtime_profile: Path, output: Path, source: Path | None = None) -> dict:
    """No dependency imports or subprocesses; output directory must already exist."""
    root = Path(__file__).absolute().parent.parent if source is None else source
    need(root.is_absolute())
    sources = {name: read(root / name, 262144) for name in INVENTORY}
    for package, modules in (("authority_runtime", RUNTIME), ("authority_foundation", FOUNDATION)):
        expected = {module + ".py" for module in modules}
        if package == "authority_runtime":
            expected.add("build.py")
        # Inspect only immediate Python inventory; never recurse into ignored,
        # test, credential or generated trees and never read excluded contents.
        with os.scandir(root / package) as entries:
            observed = {entry.name for entry in entries
                        if entry.name.endswith(".py") and not entry.name.startswith("test_")}
        need(observed == expected)
    recipe = read(root / "authority_runtime/build.py", 131072)
    # Do not silently run one recipe but attest different source bytes.
    need(recipe == read(Path(__file__).absolute(), 131072))
    project_raw = read(root / "pyproject.toml", 65536)
    lock_raw = read(root / "uv.lock", 2 * 1024 * 1024)
    project = tomllib.loads(project_raw.decode("utf-8"))
    need(project["tool"]["uv"]["package"] is False
         and project["project"]["optional-dependencies"]["authority-runtime"]
         == ["uvicorn>=0.56,<0.57"])
    profile_raw = read(runtime_profile, 65536)
    profile = profile_input(profile_raw)
    requirements, closure = dependencies(tomllib.loads(lock_raw.decode("utf-8")), profile)
    stream = io.BytesIO()
    stream.write(b"#!/usr/bin/env python3.13\n")
    archive_sources = {"__main__.py": SHIM, **sources}
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(archive_sources):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, archive_sources[name])
    archive_raw = stream.getvalue()
    source_hashes = {name: sha(raw) for name, raw in sorted(sources.items())}
    example = encoded(deployment_example()) + b"\n"
    manifest = {
        "format": "authority-witness-build-1",
        "status": "constructed-launch-blocked",
        "evidence": profile["evidence"],
        "native_reconciliation": "not-performed-by-builder",
        "source_identity": "content-addressed-worktree-not-a-merged-sha",
        "source_sha256": sha(encoded(source_hashes)), "sources": source_hashes,
        "archive_inventory": {name: sha(raw) for name, raw in sorted(archive_sources.items())},
        "recipe_sha256": sha(recipe), "pyproject_sha256": sha(project_raw),
        "lock_sha256": sha(lock_raw), "archive_sha256": sha(archive_raw),
        "requirements_sha256": sha(requirements), "dependencies": closure,
        "runtime_profile_input_sha256": sha(profile_raw),
        "runtime_profile_sha256": sha(encoded(profile)), "runtime_profile": profile,
        "deployment_example_sha256": sha(example),
        "prerequisites_sha256": sha(PREREQUISITES),
    }
    products = {
        "authority-witness.pyz": archive_raw, "requirements-runtime.txt": requirements,
        "deployment.example.json": example, "RUNTIME-PREREQUISITES.txt": PREREQUISITES,
        "build-manifest.json": encoded(manifest) + b"\n",
    }
    directory = output_directory(output)
    created = []
    try:
        # Refuse extras/old products instead of mixing releases or overwriting.
        need(not os.listdir(directory))
        for name, raw in products.items():
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o700 if name.endswith(".pyz") else 0o600, dir_fd=directory)
            created.append(name)
            try:
                view = memoryview(raw)
                while view:
                    count = os.write(fd, view)
                    need(count > 0)
                    view = view[count:]
                os.fchmod(fd, 0o700 if name.endswith(".pyz") else 0o600)
                os.fsync(fd)
            finally:
                os.close(fd)
        os.fsync(directory)
    except BaseException:
        for name in created:
            os.unlink(name, dir_fd=directory)
        raise
    finally:
        os.close(directory)
    return manifest


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise BuildFailure("invalid-build-arguments")


def main(argv=None):
    parser = Parser(description="Offline witness builder; never launches or installs.")
    parser.add_argument("--runtime-profile", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    try:
        args = parser.parse_args(argv)
        build(runtime_profile=args.runtime_profile, output=args.output)
        print("constructed-launch-blocked")
        return 0
    except SystemExit as error:
        return 0 if error.code == 0 else 2
    except BaseException:
        print("build-input-refused", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
