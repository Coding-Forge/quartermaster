"""Enabled supported entry, real acquisition/runtime, fail-closed image cases.

Explicit image-only discovery; wrong UID, missing image or missing Driver18
fails, never skips. These negative cases do not replace positive image smoke.
Only external MI/HTTP/KV/OBO/ODBC/network boundaries are mocked.
"""

import asyncio
import base64
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pyodbc

sys.path.insert(0, "/app/ontology")
sys.path.append("/test-contracts/managed")

from managed_materials import ProtectedAcquisition
from managed_runtime import ManagedRuntime
from managed_startup import main
from test_managed_acquisition import bootstrap_document, encode
from test_managed_supported_startup_support import build_delivery, install_external_boundaries
import test_managed_supported_startup_image as core


def delivery_fault(delivery, fault):
    """Only settings bytes and their delivery-integrity bindings may change."""
    bundle = json.loads(base64.b64decode(delivery["raw_base64"], validate=True))
    entries = {entry["id"]: entry for entry in bundle["artifacts"]}
    original = {name: base64.b64decode(entry["base64"], validate=True)
                for name, entry in entries.items()}
    settings = json.loads(original["settings"])
    if fault == "invalid-settings":
        del settings["tenant_id"]
    elif fault == "mixed-generation":
        settings["generation"] = "test-only-other-generation"
    else:
        raise AssertionError("unknown selected fault")

    def replace(name, raw):
        entries[name].update(length=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                             base64=base64.b64encode(raw).decode())

    changed_settings = encode(settings)
    replace("settings", changed_settings)
    release = json.loads(original["release"])
    release["artifacts"]["settings"] = {
        "length": len(changed_settings), "sha256": hashlib.sha256(changed_settings).hexdigest()}
    replace("release", encode(release))
    for name in entries:
        if name not in ("settings", "release"):
            if base64.b64decode(entries[name]["base64"], validate=True) != original[name]:
                raise AssertionError("unselected artifact changed")
    raw = encode(bundle)
    return delivery | {"raw_base64": base64.b64encode(raw).decode(),
                       "bootstrap": bootstrap_document(raw), "settings": settings}


class ManagedEnabledStartupRejectionImageTests(unittest.TestCase):
    def setUp(self):
        core.ManagedSupportedStartupImageTests.setUp(self)
        self.assertEqual(Path(ManagedRuntime.__init__.__code__.co_filename).resolve(),
                         Path("/app/ontology/managed_runtime.py"))
        self.assertIn("ODBC Driver 18 for SQL Server", pyodbc.drivers())
        previous_logging = logging.root.manager.disable
        self.addCleanup(logging.disable, previous_logging)

    def test_enabled_invalid_settings_or_mixed_generation_reaches_real_runtime_then_closes_without_listening(self):
        from cryptography.hazmat.primitives import hashes
        import jwt

        baseline = build_delivery(
            pins=self.pins, certificate_pin=self.certificate.fingerprint(hashes.SHA256()).hex(),
            now=self.now, profile="direct-https")
        for fault in ("positive-control", "invalid-settings", "mixed-generation"):
            with self.subTest(fault=fault):
                delivery = baseline if fault == "positive-control" else delivery_fault(baseline, fault)
                ledger = self.directory / (fault + ".events.jsonl")
                fixture = self.directory / (fault + ".fixture.json")
                jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.jwt_key.public_key(), as_dict=True)
                fixture.write_text(json.dumps({
                    "delivery": delivery, "ledger": str(ledger),
                    "certificate_bundle": self.certificate_pem + self.key_pem,
                    "jwks": {"keys": [jwk | {"kid": "image-test-jwk", "alg": "RS256", "use": "sig"}]},
                }))
                fixture.chmod(0o600)
                owned_fds, observed = [], set()
                original_memfd = os.memfd_create

                def memfd(*args):
                    fd = original_memfd(*args)
                    owned_fds.append(fd)
                    return fd

                watched = {
                    ProtectedAcquisition.__init__.__code__: "protected-acquisition",
                    ProtectedAcquisition.close.__code__: "acquisition-cleanup",
                    ManagedRuntime.__init__.__code__: "real-runtime",
                }

                def profile(frame, event, argument):
                    if event == "call" and frame.f_code in watched:
                        observed.add(watched[frame.f_code])

                def listener_control(app, **kwargs):
                    if fault != "positive-control":
                        raise AssertionError("invalid input reached listener")

                    async def lifespan():
                        # The unchanged real startup must finish composition
                        # and own its real lifespan cleanup. This bounded
                        # listener-boundary control is not live image smoke.
                        async with app.router.lifespan_context(app):
                            pass

                    asyncio.run(lifespan())

                stdout, stderr = io.StringIO(), io.StringIO()
                with install_external_boundaries(fixture), \
                        patch("os.memfd_create", side_effect=memfd), \
                        patch("uvicorn.run", side_effect=listener_control) as listener, \
                        redirect_stdout(stdout), redirect_stderr(stderr):
                    previous_profile = sys.getprofile()
                    try:
                        # Observe calls without replacing any production
                        # acquisition/runtime/composition implementation.
                        sys.setprofile(profile)
                        result = main()
                    finally:
                        sys.setprofile(previous_profile)
                positive = fault == "positive-control"
                self.assertEqual(result, 0 if positive else 1)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(stderr.getvalue(), "" if positive else "managed-startup-failed\n")
                self.assertEqual(observed, set(watched.values()))
                events = core.ManagedSupportedStartupImageTests.events(ledger)
                self.assertEqual(sum(event["kind"] == "bundle" for event in events), 1)
                self.assertFalse(any(event["kind"] in (
                    "sql", "sql-connect", "obo", "witness-current") for event in events))
                self.assertTrue(owned_fds, "real nonroot sealed acquisition was not exercised")
                for fd in owned_fds:
                    with self.assertRaises(OSError):
                        os.fstat(fd)
                if positive:
                    listener.assert_called_once()
                    self.assertTrue(any(event["kind"] == "kv" for event in events))
                else:
                    listener.assert_not_called()
                    self.assertFalse(any(event["kind"] == "kv" for event in events))


if __name__ == "__main__":
    unittest.main()
