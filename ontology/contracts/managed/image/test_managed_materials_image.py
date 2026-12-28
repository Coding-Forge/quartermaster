"""Executable production-image material/disabled-startup tests, never skipped.

Run explicitly inside the production image as its configured UID/GID, mounting
contracts read-only at /test-contracts. This is NOT the still-required positive
startup/auth/native/browser image integration proof.
"""

import base64
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

# Do not import production code from the mounted test tree.
sys.path.insert(0, "/app/ontology")
sys.path.append("/test-contracts/managed")

from managed_bootstrap import BootstrapError
from managed_materials import SealedMaterials, prepare_native_materials
from test_managed_acquisition import NOW, encode
from test_managed_portable_support import FIXTURES, projected_inputs, source_mapping


def source_bundle():
    """New delivery wrapper around unchanged, independently pinned projections."""
    portable = projected_inputs()
    pins = json.loads((FIXTURES / "portable-projection-pins.json").read_text())
    mapping = source_mapping(manifest_pin=pins["manifest_sha256"],
                             fidelity_pin=pins["float64_fidelity_sha256"])
    uid = mapping.source_uid
    artifacts = {name: b"{}" for name in (
        "settings", "policy", "qualification", "binding", "packaging",
        "transport-qualification", "clock-source",
    )}
    artifacts["mapping/" + uid] = encode(mapping.model_dump(mode="json"))
    artifacts["manifest/" + uid] = portable.raw_manifest
    artifacts["fidelity/" + uid] = portable.raw_fidelity
    captures = {}
    for name, raw in portable.captures.items():
        logical_id = "capture/" + uid + "/" + name
        artifacts[logical_id] = raw
        captures[name] = logical_id
    artifacts["materials-index"] = encode({
        "format": "ontology-managed-material-index-v1",
        "capture_manifest_sha256": pins["manifest_sha256"],
        "float64_fidelity_sha256": pins["float64_fidelity_sha256"],
        "sources": [{
            "source_uid": uid, "mapping": "mapping/" + uid, "manifest": "manifest/" + uid,
            "captures": captures, "fidelity": "fidelity/" + uid,
            "fidelity_capture": "qm_silver_supplier",
        }],
    })
    artifacts["release"] = encode({
        "format": "ontology-managed-release-v1", "generation": "test-only-generation",
        "valid_from": "2026-12-18T00:00:00Z", "valid_until": "2026-12-19T00:00:00Z",
        "artifacts": {
            name: {"length": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, raw in artifacts.items()
        },
    })
    document = {
        "format": "ontology-managed-materials-v1", "generation": "test-only-generation",
        "artifacts": [{
            "id": name, "length": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "encoding": "utf-8", "base64": base64.b64encode(raw).decode(),
        } for name, raw in artifacts.items()],
    }
    return document, artifacts


class ManagedProductionImageMaterialsTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual((os.getuid(), os.geteuid(), os.getgid(), os.getegid()),
                         (10001, 10001, 10001, 10001),
                         "Required production-image nonroot execution; not a skippable host test")
        self.assertEqual(Path("/app/ontology/managed_startup.py").is_file(), True)
        import managed_materials
        self.assertEqual(Path(managed_materials.__file__).resolve(),
                         Path("/app/ontology/managed_materials.py"))

    def test_real_sealed_memfds_preserve_every_source_byte_and_reject_owner_writes_grow_and_shrink(self):
        document, expected = source_bundle()
        materials = SealedMaterials(encode(document))
        fds = []
        try:
            required_seals = (fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW
                              | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            for name, raw in expected.items():
                with self.subTest(logical_id=name):
                    self.assertEqual(materials.read(name), raw)
                    path = materials.owned_path(name)
                    self.assertRegex(path, r"^/proc/self/fd/[0-9]+$")
                    fd = int(path.rsplit("/", 1)[1])
                    fds.append(fd)
                    self.assertEqual(os.fstat(fd).st_mode & 0o777, 0o400)
                    self.assertEqual(fcntl.fcntl(fd, fcntl.F_GET_SEALS), required_seals)
                    # The original memfd descriptor is writable despite mode
                    # 0400. These failures therefore exercise kernel seals.
                    for effect in (
                        lambda: os.pwrite(fd, b"x", 0),
                        lambda: os.ftruncate(fd, len(raw) + 1),
                        lambda: os.ftruncate(fd, len(raw) - 1),
                    ):
                        with self.assertRaises(OSError) as caught:
                            effect()
                        self.assertEqual(caught.exception.errno, errno.EPERM)
            for unowned in ("/proc/self/fd/0", "capture/unapproved/object", "../settings"):
                with self.assertRaises(BootstrapError):
                    materials.read(unowned)
        finally:
            materials.close()
        for fd in fds:
            with self.assertRaises(OSError) as caught:
                os.fstat(fd)
            self.assertEqual(caught.exception.errno, errno.EBADF)

    def test_sealed_actual_materials_prepare_123_rows_without_source_discovery_or_network(self):
        document, _ = source_bundle()
        materials = SealedMaterials(encode(document))
        try:
            with patch("socket.socket.connect", side_effect=AssertionError("network forbidden")):
                native = prepare_native_materials(materials)
            self.assertEqual(len(native.source_materials), 1)
            self.assertEqual(len(native.source_materials[0].records), 123)
            self.assertEqual(native.retained_capture_objects, {})
            self.assertEqual(native.source_materials[0].history_status, "baseline-only")
        finally:
            materials.close()

    def test_duplicate_unknown_id_hash_or_release_mismatch_rejects_and_closes_partially_installed_fds(self):
        for fault in ("duplicate", "unknown", "hash", "release"):
            with self.subTest(fault=fault):
                document, _ = source_bundle()
                if fault == "duplicate":
                    document["artifacts"].append(dict(document["artifacts"][0]))
                elif fault == "unknown":
                    document["artifacts"][1]["id"] = "../unowned"
                elif fault == "hash":
                    document["artifacts"][1]["sha256"] = "0" * 64
                else:
                    document["artifacts"].pop(0)
                allocated = []
                original_create = os.memfd_create

                def create(*args):
                    fd = original_create(*args)
                    allocated.append(fd)
                    return fd

                with patch("managed_materials.os.memfd_create", side_effect=create):
                    with self.assertRaises(BootstrapError):
                        SealedMaterials(encode(document))
                self.assertTrue(allocated)
                for fd in allocated:
                    with self.assertRaises(OSError) as caught:
                        os.fstat(fd)
                    self.assertEqual(caught.exception.errno, errno.EBADF)

    def test_real_supported_command_disabled_or_missing_bootstrap_never_serves_or_acquires(self):
        environment = dict(os.environ)
        environment.pop("ONTOLOGY_MANAGED_BOOTSTRAP", None)
        for enabled, code in (("false", 0), ("true", 1)):
            with self.subTest(enabled=enabled):
                result = subprocess.run(
                    [sys.executable, "ontology/managed_startup.py"], cwd="/app",
                    env=environment | {"ONTOLOGY_MANAGED_ENABLED": enabled},
                    capture_output=True, timeout=15, check=False,
                )
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(result.stderr, b"" if code == 0 else b"managed-startup-failed\n")


if __name__ == "__main__":
    unittest.main()
