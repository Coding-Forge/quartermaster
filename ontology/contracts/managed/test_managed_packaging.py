"""Packaging inventory guards over disposable test-only package fixtures."""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from managed_canonical import ManagedError
from managed_packaging import measure_packaged_artifacts, require_packaged_artifacts


GROUPS = {"native_transport_fingerprint": ("test-package/a.bin", "test-package/b.bin"),
          "target_verifier_fingerprint": ("test-package/a.bin",)}
CONTENTS = {"test-package/a.bin": b"test-only-package-a\n",
            "test-package/b.bin": b"test-only-package-b\n"}


class ManagedPackagingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = self.enterContext(TemporaryDirectory())
        self.root = Path(self.temporary)
        for name, raw in CONTENTS.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)
        self.enterContext(patch("managed_packaging.ARTIFACT_GROUPS", GROUPS))
        # Expected pins derived independently from fixed test bytes, never the
        # files proposed to the production measurement function.
        self.files = {name: {"length": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                      for name, raw in CONTENTS.items()}
        self.pins = {
            group: hashlib.sha256(json.dumps({
                "format": "ontology-managed-packaging-v1", "group": group,
                "files": {name: self.files[name] for name in sorted(set(members))},
            }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            for group, members in GROUPS.items()
        }

    def test_exact_package_bytes_and_group_membership_match_independent_test_composition_pins(self):
        measured = require_packaged_artifacts(
            repository_root=self.root, independently_approved_fingerprints=self.pins)
        self.assertEqual(measured.files, self.files)
        self.assertEqual(measured.fingerprints, self.pins)
        for pins in ({}, self.pins | {"unapproved": "a" * 64},
                     self.pins | {"native_transport_fingerprint": "0" * 64}):
            with self.subTest(keys=list(pins)):
                with self.assertRaises(ManagedError) as caught:
                    require_packaged_artifacts(
                        repository_root=self.root, independently_approved_fingerprints=pins)
                self.assertEqual(caught.exception.code, "packaged-artifact-incompatible")

    def test_changed_bytes_fail_retained_pin_without_adopting_new_measurement(self):
        (self.root / "test-package/a.bin").write_bytes(CONTENTS["test-package/a.bin"] + b"\n")
        with self.assertRaises(ManagedError) as caught:
            require_packaged_artifacts(
                repository_root=self.root, independently_approved_fingerprints=self.pins)
        self.assertEqual(caught.exception.code, "packaged-artifact-incompatible")

    def test_missing_empty_or_symlinked_artifacts_fail_closed(self):
        path = self.root / "test-package/a.bin"
        for state in ("missing", "empty", "symlink"):
            with self.subTest(state=state):
                if path.exists() or path.is_symlink():
                    path.unlink()
                if state == "empty":
                    path.write_bytes(b"")
                elif state == "symlink":
                    path.symlink_to(self.root / "test-package/b.bin")
                with self.assertRaises(ManagedError) as caught:
                    measure_packaged_artifacts(repository_root=self.root)
                self.assertEqual(caught.exception.code, "packaged-artifact-unavailable")


if __name__ == "__main__":
    unittest.main()
