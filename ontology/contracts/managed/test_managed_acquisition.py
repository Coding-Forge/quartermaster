"""Real acquisition/clock/KV code, replacing only external SDK/HTTP/time inputs.

No Azure access, credentials, SQL or listener. Real nonroot sealed-descriptor
installation belongs to the separately executable image tests.
"""

import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY.parent / "foundry" / "service"))

from managed_bootstrap import Bootstrap, BootstrapError, from_environment, strict_json
from managed_materials import BundleDownload, GovernmentSecrets, ProcessClock, ResponseEvidence


NOW = datetime(2026, 12, 18, 21, tzinfo=timezone.utc)
MI_CLIENT = "00000000-0000-4000-8000-000000000001"
BUNDLE_URL = "https://testonlymaterials.blob.core.usgovcloudapi.net/managed/release.json"
SECRET = "https://test-only-vault.vault.usgovcloudapi.net/secrets/cursor/" + "a" * 32


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def bootstrap_document(raw=b'{"delivery":"test-only"}'):
    return {
        "format": "ontology-managed-bootstrap-v1", "bundle_url": BUNDLE_URL,
        "bundle_version": "test-only-immutable-version",
        "bundle_sha256": hashlib.sha256(raw).hexdigest(), "bundle_length": len(raw),
        "managed_identity_client_id": MI_CLIENT,
        "allowed_storage_accounts": ["testonlymaterials"],
        "connect_timeout_seconds": 2, "transfer_timeout_seconds": 5,
        "max_clock_error_ms": 1000, "clock_refresh_seconds": 30,
    }


def clock_qualification():
    return {
        "format": "ontology-managed-clock-source-v1",
        "endpoint": "https://testonlymaterials.blob.core.usgovcloudapi.net",
        "timestamp_semantics": "authenticated-uncached-response-date-utc",
        "qualification_reference": "test-only-qualified-clock-source",
        "max_service_error_ms": 0, "header_precision_ms": 1000,
        "permitted_drift_ppm": 10, "max_rtt_ms": 200,
        "valid_from": (NOW - timedelta(hours=1)).isoformat(),
        "valid_until": (NOW + timedelta(hours=1)).isoformat(),
    }


def evidence(*, date=NOW, before=100.0, after=100.1, offset=(9.9999, 10.0001)):
    return ResponseEvidence(date, before, after, before + 10, after + 10, offset, offset)


class DownloadStream(httpx.SyncByteStream):
    def __init__(self, chunks):
        self.chunks, self.closed, self.reads = chunks, False, 0

    def __iter__(self):
        if self.closed:
            raise AssertionError("read after close")
        for chunk in self.chunks:
            self.reads += 1
            yield chunk

    def close(self):
        self.closed = True


class AsyncDownloadStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks, self.closed, self.reads = chunks, False, 0

    async def __aiter__(self):
        if self.closed:
            raise AssertionError("read after close")
        for chunk in self.chunks:
            self.reads += 1
            yield chunk

    async def aclose(self):
        self.closed = True


class ManagedBootstrapTests(unittest.TestCase):
    def test_disabled_does_not_parse_bootstrap_and_enabled_requires_closed_exact_types(self):
        self.assertIsNone(from_environment({}))
        self.assertIsNone(from_environment({
            "ONTOLOGY_MANAGED_ENABLED": "false", "ONTOLOGY_MANAGED_BOOTSTRAP": "not-json",
        }))
        document = bootstrap_document()
        self.assertEqual(from_environment({
            "ONTOLOGY_MANAGED_ENABLED": "true", "ONTOLOGY_MANAGED_BOOTSTRAP": encode(document).decode(),
        }), Bootstrap.parse(encode(document)))
        for changes in (
            {"bundle_length": True}, {"transfer_timeout_seconds": 31},
            {"bundle_url": BUNDLE_URL + "?versionid=other"},
            {"bundle_url": BUNDLE_URL.replace("usgovcloudapi.net", "windows.net")},
            {"bundle_url": BUNDLE_URL.replace("testonlymaterials", "unapproved")},
            {"managed_identity_client_id": "not-a-client-id"}, {"unknown": "denied"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(BootstrapError):
                    Bootstrap.parse(encode(document | changes))
        for enabled in ("TRUE", "1", True, None):
            with self.subTest(enabled=enabled):
                with self.assertRaises(BootstrapError):
                    from_environment({"ONTOLOGY_MANAGED_ENABLED": enabled})

    def test_bundle_json_rejects_duplicate_names_nonfinite_invalid_utf8_and_oversize(self):
        for raw in (b'{"id":1,"id":2}', b'{"value":NaN}', b'{"value":Infinity}', b"\xff"):
            with self.subTest(raw=raw):
                with self.assertRaises(BootstrapError):
                    strict_json(raw, 1024)
        with self.assertRaises(BootstrapError):
            strict_json(b'{"a":1}', 6)


class ManagedBundleDownloadTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.raw = b'{"delivery":"test-only"}'
        self.bootstrap = Bootstrap.parse(encode(bootstrap_document(self.raw)))
        self.credential = Mock()
        self.credential.get_token.return_value = SimpleNamespace(token="test-only-storage-token")
        self.identity = self.enterContext(patch(
            "azure.identity.ManagedIdentityCredential", return_value=self.credential))
        self.requests = []
        self.headers = [
            ("Date", format_datetime(NOW, usegmt=True)),
            ("Content-Length", str(len(self.raw))),
            ("x-ms-version-id", self.bootstrap.bundle_version),
        ]
        self.status, self.chunks, self.streams = 200, [self.raw[:5], self.raw[5:]], []
        self.transport = self.enterContext(patch(
            "httpx.AsyncHTTPTransport", side_effect=lambda **kw: httpx.MockTransport(self.response)))
        self.enterContext(patch("managed_materials._sample", side_effect=[
            (100.0, 110.0, (9.9999, 10.0001)),
            (100.1, 110.1, (9.9999, 10.0001)),
        ]))
        self.enterContext(patch("managed_materials.time.monotonic", return_value=100.05))

    async def response(self, request):
        self.requests.append(request)
        stream = AsyncDownloadStream(self.chunks)
        self.streams.append(stream)
        return httpx.Response(self.status, headers=self.headers, stream=stream)

    def test_download_uses_only_selected_uami_exact_version_scope_and_complete_hashed_bytes(self):
        download = BundleDownload(self.bootstrap)
        try:
            raw, observed = download.fetch()
            self.assertEqual(raw, self.raw)
            self.assertEqual(observed.date, NOW)
            self.identity.assert_called_once()
            arguments = self.identity.call_args.kwargs
            self.assertEqual(arguments["client_id"], MI_CLIENT)
            self.assertEqual(arguments["retry_total"], 0)
            self.credential.get_token.assert_called_once_with("https://storage.azure.com/.default")
            self.transport.assert_called_once_with(retries=0)
            self.assertEqual(len(self.requests), 1)
            request = self.requests[0]
            self.assertEqual(str(request.url.copy_with(query=None)), BUNDLE_URL)
            self.assertEqual(dict(request.url.params), {"versionid": self.bootstrap.bundle_version})
            self.assertEqual(request.headers["accept-encoding"], "identity")
            self.assertIn("no-cache", request.headers["cache-control"])
            self.assertEqual(request.headers["authorization"], "Bearer test-only-storage-token")
            self.assertTrue(all(stream.closed for stream in self.streams))
        finally:
            download.close()
        self.credential.close.assert_called_once()

    def test_redirect_wrong_version_ambiguous_or_cached_evidence_and_body_mismatch_are_not_adopted(self):
        # One independent acquisition per fault; no automatic retry/fallback.
        cases = (
            ("redirect", 302, self.headers, self.chunks),
            ("wrong-version", 200, [(k, "other" if k == "x-ms-version-id" else v)
                                    for k, v in self.headers], self.chunks),
            ("duplicate-date", 200, self.headers + [self.headers[0]], self.chunks),
            ("cached", 200, self.headers + [("Age", "0")], self.chunks),
            ("compressed", 200, self.headers + [("Content-Encoding", "gzip")], self.chunks),
            ("truncated", 200, self.headers, [self.raw[:-1]]),
            ("wrong-digest", 200, self.headers, [b"x" * len(self.raw)]),
            ("overflow", 200, self.headers, [self.raw, b"x"]),
        )
        for name, status, headers, chunks in cases:
            with self.subTest(name=name):
                self.status, self.headers, self.chunks = status, headers, chunks
                self.requests.clear()
                with patch("managed_materials._sample", return_value=(
                    100.0, 110.0, (9.9999, 10.0001))):
                    download = BundleDownload(self.bootstrap)
                    try:
                        with self.assertRaises(BootstrapError):
                            download.fetch()
                    finally:
                        download.close()
                self.assertEqual(len(self.requests), 1)
                self.assertTrue(self.streams[-1].closed)


class ManagedProcessClockTests(unittest.TestCase):
    def setUp(self):
        self.bootstrap = Bootstrap.parse(encode(bootstrap_document()))

    def test_header_quantization_rtt_and_drift_remain_in_conservative_utc_interval(self):
        clock = ProcessClock(self.bootstrap, clock_qualification(), evidence())
        with patch("managed_materials._sample", return_value=(
            100.1, 110.1, (9.9999, 10.0001))):
            now, error = clock()
        self.assertLessEqual(now - timedelta(seconds=error), NOW)
        self.assertGreaterEqual(now + timedelta(seconds=error), NOW + timedelta(seconds=1.1))
        self.assertGreaterEqual(error, 0.55)
        with patch("managed_materials._sample", return_value=(
            101.1, 111.1, (9.9999, 10.0001))):
            later, later_error = clock()
        self.assertEqual(later - now, timedelta(seconds=1))
        self.assertGreater(later_error, error)
        self.assertNotEqual(clock.process_uuid, ProcessClock(
            self.bootstrap, clock_qualification(), evidence()).process_uuid)

    def test_inconsistent_refresh_or_suspend_is_permanently_invalid_not_optimistically_reanchored(self):
        for fault in ("wrong-time", "suspend", "backwards"):
            with self.subTest(fault=fault):
                clock = ProcessClock(self.bootstrap, clock_qualification(), evidence())
                with self.assertRaises(BootstrapError):
                    if fault == "wrong-time":
                        clock.refresh(evidence(date=NOW + timedelta(minutes=5), before=101, after=101.1))
                    else:
                        sample = ((100.2, 112.2, (11.9999, 12.0001)) if fault == "suspend"
                                  else (99.9, 109.9, (9.9999, 10.0001)))
                        with patch("managed_materials._sample", return_value=sample):
                            clock()
                with self.assertRaises(BootstrapError):
                    clock.refresh(evidence(before=101, after=101.1))

    def test_unqualified_endpoint_excessive_rtt_expired_evidence_and_refresh_deadline_deny(self):
        for changes in (
            {"endpoint": "https://other.blob.core.usgovcloudapi.net"},
            {"header_precision_ms": 0}, {"max_service_error_ms": 600},
            {"valid_until": (NOW - timedelta(seconds=1)).isoformat()},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(BootstrapError):
                    ProcessClock(self.bootstrap, clock_qualification() | changes, evidence())
        with self.assertRaises(BootstrapError):
            ProcessClock(self.bootstrap, clock_qualification(), evidence(after=101))
        clock = ProcessClock(self.bootstrap, clock_qualification(), evidence())
        with patch("managed_materials._sample", return_value=(
            131.0, 141.0, (9.9999, 10.0001))):
            with self.assertRaises(BootstrapError):
                clock()


class ManagedGovernmentSecretTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket.create_connection", "socket.socket.connect", "socket.socket.connect_ex"):
            self.enterContext(patch(name, side_effect=AssertionError("external I/O forbidden")))
        self.identity = Mock()
        self.identity.__enter__ = Mock(return_value=self.identity)
        self.identity.__exit__ = Mock(return_value=False)
        self.identity_factory = self.enterContext(patch(
            "azure.identity.ManagedIdentityCredential", return_value=self.identity))
        self.vault = Mock()
        self.vault.__enter__ = Mock(return_value=self.vault)
        self.vault.__exit__ = Mock(return_value=False)
        self.vault_factory = self.enterContext(patch(
            "azure.keyvault.secrets.SecretClient", return_value=self.vault))
        self.secret = SimpleNamespace(
            id=SECRET, value=base64.b64encode(b"k" * 32).decode(),
            properties=SimpleNamespace(
                version="a" * 32, enabled=True,
                not_before=NOW - timedelta(hours=1), expires_on=NOW + timedelta(hours=1)))
        self.vault.get_secret.return_value = self.secret
        self.now = NOW
        self.secrets = GovernmentSecrets(
            client_id=MI_CLIENT, settings=SimpleNamespace(cursor=SimpleNamespace(secret_url=SECRET)),
            clock=lambda: (self.now, 0.1))

    def test_cursor_uses_exact_existing_vault_version_same_explicit_uami_and_closes_clients(self):
        self.assertEqual(self.secrets.cursor_key(), b"k" * 32)
        self.vault.get_secret.assert_called_once_with("cursor", "a" * 32)
        self.assertEqual(self.identity_factory.call_args.kwargs["client_id"], MI_CLIENT)
        self.assertEqual(self.identity_factory.call_args.kwargs["retry_total"], 0)
        self.assertEqual(self.vault_factory.call_args.kwargs["vault_url"],
                         "https://test-only-vault.vault.usgovcloudapi.net")
        self.assertEqual(self.vault_factory.call_args.kwargs["redirect_max"], 0)
        self.identity.__exit__.assert_called_once()
        self.vault.__exit__.assert_called_once()
        self.secrets.check_cached(SECRET)
        self.now += timedelta(hours=2)
        with self.assertRaises(BootstrapError):
            self.secrets.check_cached(SECRET)

    def test_wrong_version_disabled_near_expiry_and_unpinned_reference_never_fallback(self):
        for name in ("version", "id", "disabled", "expires"):
            with self.subTest(name=name):
                value = deepcopy(self.secret)
                if name == "version":
                    value.properties.version = "b" * 32
                elif name == "id":
                    value.id = SECRET.replace("cursor", "other")
                elif name == "disabled":
                    value.properties.enabled = False
                else:
                    value.properties.expires_on = NOW + timedelta(seconds=60)
                self.vault.get_secret.return_value = value
                with self.assertRaises(BootstrapError):
                    self.secrets.cursor_key()
        self.vault.get_secret.reset_mock()
        for reference in (SECRET.rsplit("/", 1)[0], SECRET.replace("usgovcloudapi.net", "azure.net")):
            with self.subTest(reference=reference):
                with self.assertRaises(BootstrapError):
                    self.secrets.secret(reference)
        self.vault.get_secret.assert_not_called()


if __name__ == "__main__":
    unittest.main()
