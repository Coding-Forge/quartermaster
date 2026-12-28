"""Exact-version Government acquisition and process-owned sealed materials.

No disk cache, generic path loader, extraction, SQL or witness custody.
"""

import asyncio
import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
import math
import os
import re
import socket
import threading
import time
from urllib.parse import urlsplit
from uuid import uuid4

from managed_bootstrap import (
    BootstrapError, MANAGED_GID, MANAGED_UID, MAX_ARTIFACT_BYTES, MAX_ARTIFACTS,
    MAX_BUNDLE_BYTES, STORAGE_SCOPE, strict_json,
)


def _check(condition, code="managed-materials-invalid"):
    if not condition:
        raise BootstrapError(code)


def _closed(value, fields):
    _check(type(value) is dict and set(value) == set(fields))
    return value


@dataclass(frozen=True)
class ResponseEvidence:
    date: datetime
    before: float
    after: float
    boot_before: float
    boot_after: float
    before_offset: tuple[float, float]
    after_offset: tuple[float, float]


def _boottime():
    # CLOCK_BOOTTIME includes suspend, unlike CLOCK_MONOTONIC on Linux.
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def _sample():
    before = time.monotonic()
    boot = _boottime()
    after = time.monotonic()
    _check(math.isfinite(before) and math.isfinite(boot) and math.isfinite(after)
           and after >= before, "managed-clock-unavailable")
    # Simultaneous BOOTTIME-MONOTONIC lies in this measured bracket. No
    # invented millisecond tolerance for suspend/resume detection.
    return after, boot, (math.nextafter(boot - after, -math.inf),
                         math.nextafter(boot - before, math.inf))


class _BundleLoop(asyncio.SelectorEventLoop):
    """Private acquisition loop with one non-joining DNS worker.

    The OS resolver is not cancellable. Never put it in asyncio's default
    ThreadPoolExecutor: Python joins those threads even after loop.close().
    This bounded daemon performs ONLY getaddrinfo (no HTTP, tokens or secrets).
    Cancellation abandons its result; it cannot keep interpreter exit waiting.
    No other executor work or reverse resolution is admitted on this loop.
    """

    def __init__(self):
        super().__init__()
        self._dns_started = False

    async def getaddrinfo(self, host, port, *, family=0, type=0, proto=0, flags=0):
        _check(not self._dns_started, "managed-bundle-resolution-unavailable")
        self._dns_started = True
        pending = self.create_future()

        def finish(result, error):
            if pending.done():
                return
            if error is not None:
                pending.set_exception(BootstrapError("managed-bundle-resolution-unavailable"))
            else:
                pending.set_result(result)

        def resolve():
            try:
                result = socket.getaddrinfo(host, port, family, type, proto, flags)
                error = None
            except Exception:
                result, error = None, True
            try:
                # The loop may already have timed out and closed. Never reuse
                # or adopt a late result, and never emit remote diagnostics.
                self.call_soon_threadsafe(finish, result, error)
            except RuntimeError:
                pass

        worker = threading.Thread(target=resolve, daemon=True, name="managed-bundle-dns")
        worker.start()
        return await pending

    async def getnameinfo(self, sockaddr, flags=0):
        raise BootstrapError("managed-bundle-resolution-unavailable")

    def run_in_executor(self, executor, func, *args):
        # Fail closed if a transport change would introduce joining executor
        # threads. This acquisition path has no approved executor operations.
        raise BootstrapError("managed-bundle-executor-unavailable")


class BundleDownload:
    def __init__(self, bootstrap):
        from azure.identity import ManagedIdentityCredential
        from azure.core.pipeline.transport import RequestsTransport

        self.bootstrap = bootstrap
        self.credential = ManagedIdentityCredential(
            client_id=bootstrap.managed_identity_client_id,
            transport=RequestsTransport(use_env_settings=False),
            retry_total=0, connection_timeout=bootstrap.connect_timeout_seconds,
            read_timeout=bootstrap.transfer_timeout_seconds)

    def fetch(self):
        token = self.credential.get_token(STORAGE_SCOPE).token
        _check(type(token) is str and 0 < len(token) <= 24576, "managed-bundle-unavailable")
        # This synchronous boundary is used only before serving and by the
        # refresh thread. Its resolver is explicitly NOT a joining executor;
        # merely closing an ordinary private loop would not bound process exit.
        loop = _BundleLoop()
        try:
            return loop.run_until_complete(self._fetch(token))
        finally:
            loop.close()
            token = None

    async def _fetch(self, token):
        import httpx

        b = self.bootstrap
        deadline = asyncio.get_running_loop().time() + b.transfer_timeout_seconds
        client = httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=0), follow_redirects=False, trust_env=False,
            timeout=httpx.Timeout(b.transfer_timeout_seconds, connect=b.connect_timeout_seconds))
        response = None
        try:
            # Cancellation covers connect/TLS, ALL response headers and full
            # body consumption, even if a peer never fills one iter_raw chunk.
            async with asyncio.timeout_at(deadline):
                before, boot_before, before_offset = _sample()
                request = client.build_request(
                    "GET", b.bundle_url, params={"versionid": b.bundle_version},
                    headers={"Authorization": "Bearer " + token, "Accept-Encoding": "identity",
                             "Cache-Control": "no-cache, no-store", "Pragma": "no-cache",
                             "x-ms-version": "2023-11-03"},
                )
                response = await client.send(request, stream=True)
                _check(response.status_code == 200, "managed-bundle-unavailable")
                for header in ("date", "content-length", "x-ms-version-id"):
                    _check(len(response.headers.get_list(header)) == 1)
                _check(response.headers["x-ms-version-id"] == b.bundle_version
                       and response.headers["content-length"] == str(b.bundle_length)
                       and response.headers.get("content-encoding", "identity") == "identity"
                       and "age" not in response.headers and "via" not in response.headers
                       and "x-cache" not in response.headers)
                stamp = response.headers["date"]
                _check(re.fullmatch(
                    r"[A-Z][a-z]{2}, [0-9]{2} [A-Z][a-z]{2} [0-9]{4} "
                    r"[0-9]{2}:[0-9]{2}:[0-9]{2} GMT", stamp) is not None)
                date = parsedate_to_datetime(stamp)
                raw = bytearray()
                async for chunk in response.aiter_raw(chunk_size=16384):
                    _check(len(raw) + len(chunk) <= b.bundle_length)
                    _check(asyncio.get_running_loop().time() < deadline,
                           "managed-bundle-deadline")
                    raw.extend(chunk)
                after, boot_after, after_offset = _sample()
                _check(asyncio.get_running_loop().time() < deadline
                       and len(raw) == b.bundle_length
                       and hashlib.sha256(raw).hexdigest() == b.bundle_sha256,
                       "managed-bundle-deadline" if asyncio.get_running_loop().time() >= deadline
                       else "managed-materials-invalid")
                return bytes(raw), ResponseEvidence(
                    date, before, after, boot_before, boot_after, before_offset, after_offset)
        except TimeoutError:
            raise BootstrapError("managed-bundle-deadline") from None
        finally:
            # Always attempt both closures, each with a separate bounded budget.
            # A failed/uncertain close cannot yield an admitted bundle/anchor.
            closed = True
            for resource in (response, client):
                if resource is not None:
                    try:
                        async with asyncio.timeout(1):
                            await resource.aclose()
                    except Exception:
                        closed = False
            _check(closed, "managed-bundle-closure-unavailable")

    def close(self):
        self.credential.close()


class SealedMaterials:
    """Only owned FD identifiers can be read; never accepts a path."""

    def __init__(self, raw):
        _check(os.getuid() == os.geteuid() == MANAGED_UID
               and os.getgid() == os.getegid() == MANAGED_GID,
               "managed-process-identity-invalid")
        bundle = _closed(strict_json(raw, MAX_BUNDLE_BYTES),
                         ("format", "generation", "artifacts"))
        _check(bundle["format"] == "ontology-managed-materials-v1"
               and type(bundle["generation"]) is str
               and re.fullmatch(r"[a-z0-9-]{1,128}", bundle["generation"]) is not None)
        artifacts = bundle["artifacts"]
        _check(type(artifacts) is list and 1 <= len(artifacts) <= MAX_ARTIFACTS)
        self.generation, self._fds, total = bundle["generation"], {}, 0
        fixed = {"settings", "policy", "qualification", "binding", "packaging", "transport-qualification",
                 "materials-index", "clock-source", "release"}
        try:
            for entry in artifacts:
                _closed(entry, ("id", "length", "sha256", "encoding", "base64"))
                name = entry["id"]
                _check(type(name) is str and (name in fixed or re.fullmatch(
                    r"(?:mapping|manifest|fidelity)/[a-z0-9-]{1,128}|"
                    r"capture/[a-z0-9-]{1,128}/[A-Za-z0-9_]{1,128}", name) is not None)
                       and name not in self._fds and entry["encoding"] == "utf-8"
                       and type(entry["length"]) is int
                       and 1 <= entry["length"] <= MAX_ARTIFACT_BYTES
                       and type(entry["base64"]) is str
                       and len(entry["base64"]) <= 4 * ((entry["length"] + 2) // 3)
                       and type(entry["sha256"]) is str
                       and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is not None)
                content = base64.b64decode(entry["base64"], validate=True)
                total += len(content)
                _check(total <= MAX_BUNDLE_BYTES and len(content) == entry["length"]
                       and hashlib.sha256(content).hexdigest() == entry["sha256"]
                       and base64.b64encode(content).decode("ascii") == entry["base64"])
                content.decode("utf-8", errors="strict")
                # All admitted artifact kinds are JSON. Validate duplicate
                # keys/constants before any downstream Pydantic JSON parser.
                # Discard this parse; retain original capture bytes unchanged.
                strict_json(content, MAX_ARTIFACT_BYTES)
                fd = os.memfd_create("ontology-managed-material", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
                try:
                    position = 0
                    while position < len(content):
                        written = os.write(fd, content[position:])
                        _check(written > 0)
                        position += written
                    os.fchmod(fd, 0o400)
                    seals = (fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW
                             | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
                    fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
                    _check(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == seals
                           and os.fstat(fd).st_mode & 0o777 == 0o400)
                    self._fds[name] = (fd, len(content), entry["sha256"])
                except BaseException:
                    os.close(fd)
                    raise
            _check(fixed <= set(self._fds))
            release = _closed(self.json("release"),
                              ("format", "generation", "artifacts", "valid_from", "valid_until"))
            _check(release["format"] == "ontology-managed-release-v1"
                   and release["generation"] == self.generation
                   and release["artifacts"] == {
                       name: {"length": length, "sha256": sha}
                       for name, (_, length, sha) in self._fds.items() if name != "release"})
            self.release = release
        except BaseException:
            self.close()
            raise

    def read(self, logical_id):
        _check(logical_id in self._fds)
        fd, length, sha = self._fds[logical_id]
        raw = os.pread(fd, length + 1, 0)
        _check(len(raw) == length and hashlib.sha256(raw).hexdigest() == sha)
        return raw

    def json(self, logical_id):
        return strict_json(self.read(logical_id), MAX_ARTIFACT_BYTES)

    def owned_path(self, logical_id):
        _check(logical_id in self._fds)
        return "/proc/self/fd/" + str(self._fds[logical_id][0])

    def close(self):
        for fd, _, _ in self._fds.values():
            os.close(fd)
        self._fds.clear()


class ProcessClock:
    """Fresh authenticated evidence, bounded interval and suspend detection."""

    def __init__(self, bootstrap, qualification, evidence):
        q = _closed(qualification, (
            "format", "endpoint", "timestamp_semantics", "qualification_reference",
            "max_service_error_ms", "header_precision_ms", "permitted_drift_ppm",
            "max_rtt_ms", "valid_from", "valid_until"))
        _check(q["format"] == "ontology-managed-clock-source-v1"
               and q["endpoint"] == "https://" + urlsplit(bootstrap.bundle_url).netloc
               and q["timestamp_semantics"] == "authenticated-uncached-response-date-utc"
               and type(q["qualification_reference"]) is str
               and 1 <= len(q["qualification_reference"]) <= 1024)
        for field, low, high in (
            ("max_service_error_ms", 0, 1000), ("header_precision_ms", 1000, 1000),
            ("permitted_drift_ppm", 1, 1000), ("max_rtt_ms", 1, 2000),
        ):
            _check(type(q[field]) is int and low <= q[field] <= high)
        self.bootstrap, self.qualification = bootstrap, q
        self.process_uuid = str(uuid4())
        self._lock, self._invalid = threading.Lock(), False
        self._anchor = None
        self._offset = None
        self.refresh(evidence)

    @staticmethod
    def _utc(value):
        _check(type(value) is str)
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        _check(result.tzinfo is not None and result.utcoffset() == timedelta(0))
        return result

    def _at(self, monotonic):
        mid, anchor, uncertainty, _, _ = self._anchor
        elapsed = monotonic - anchor
        _check(elapsed >= 0, "managed-clock-unavailable")
        error = (uncertainty + elapsed * self.qualification["permitted_drift_ppm"] / 1_000_000
                 + datetime.resolution.total_seconds())
        return mid + timedelta(seconds=elapsed), error

    def _observe_offset(self, interval):
        low, high = interval
        if self._offset is not None:
            low, high = max(low, self._offset[0]), min(high, self._offset[1])
        _check(low <= high, "managed-clock-discontinuity")
        self._offset = low, high

    def refresh(self, evidence):
        with self._lock:
            _check(not self._invalid, "managed-clock-unavailable")
            try:
                q, e = self.qualification, evidence
                rtt = e.after - e.before
                _check(0 <= rtt <= q["max_rtt_ms"] / 1000,
                       "managed-clock-unavailable")
                self._observe_offset(e.before_offset)
                self._observe_offset(e.after_offset)
                # Date is quantized to one second; permit its complete bin.
                utc_rtt = rtt * (1 + q["permitted_drift_ppm"] / 1_000_000)
                midpoint = e.date + timedelta(seconds=0.5 + utc_rtt / 2)
                error = (q["max_service_error_ms"] / 1000 + 0.5 + utc_rtt / 2
                         + e.after_offset[1] - e.after_offset[0]
                         + datetime.resolution.total_seconds())
                _check(error <= self.bootstrap.max_clock_error_ms / 1000,
                       "managed-clock-unavailable")
                if self._anchor is not None:
                    old, old_error = self._at(e.after)
                    old_error += e.after_offset[1] - e.after_offset[0]
                    _, _, _, last_boot, last_mono = self._anchor
                    _check(old_error <= self.bootstrap.max_clock_error_ms / 1000
                           and e.after - last_mono <= self.bootstrap.clock_refresh_seconds
                           and abs((old - midpoint).total_seconds()) <= old_error + error,
                           "managed-clock-inconsistent")
                    # Intersect two independently conservative intervals.
                    low = max(old - timedelta(seconds=old_error), midpoint - timedelta(seconds=error))
                    high = min(old + timedelta(seconds=old_error), midpoint + timedelta(seconds=error))
                    midpoint, error = low + (high - low) / 2, (high - low).total_seconds() / 2
                _check(self._utc(q["valid_from"]) <= midpoint - timedelta(seconds=error)
                       and midpoint + timedelta(seconds=error) < self._utc(q["valid_until"]),
                       "managed-clock-unqualified")
                self._anchor = (midpoint, e.after, error, e.boot_after, e.after)
            except BaseException:
                self._invalid = True
                raise

    def __call__(self):
        with self._lock:
            _check(not self._invalid and self._anchor is not None, "managed-clock-unavailable")
            monotonic, boot, offset = _sample()
            _, _, _, last_boot, last_monotonic = self._anchor
            try:
                _check(monotonic >= last_monotonic, "managed-clock-unavailable")
                self._observe_offset(offset)
            except BaseException:
                self._invalid = True
                raise
            mid, error = self._at(monotonic)
            error += offset[1] - offset[0]
            _check(error <= self.bootstrap.max_clock_error_ms / 1000
                   and monotonic - last_monotonic <= self.bootstrap.clock_refresh_seconds
                   and mid + timedelta(seconds=error) < self._utc(self.qualification["valid_until"]),
                   "managed-clock-unavailable")
            return mid, error

    def invalidate(self):
        with self._lock:
            self._invalid = True

    def refresh_delay(self):
        _, error = self()
        remaining = (self.bootstrap.max_clock_error_ms / 1000 - error) / (
            self.qualification["permitted_drift_ppm"] / 1_000_000)
        _check(remaining > 0, "managed-clock-unavailable")
        return min(self.bootstrap.clock_refresh_seconds / 3, remaining / 3)


class ProtectedAcquisition:
    """One immutable generation; refresh never replaces materials or policy."""

    def __init__(self, bootstrap):
        self.download, self.materials = BundleDownload(bootstrap), None
        self._stop = threading.Event()
        try:
            raw, evidence = self.download.fetch()
            self.materials = SealedMaterials(raw)
            self.clock = ProcessClock(bootstrap, self.materials.json("clock-source"), evidence)
            self.check_release()
        except BaseException:
            self.close()
            raise

    def check_release(self):
        now, error = self.clock()
        release = self.materials.release
        _check(ProcessClock._utc(release["valid_from"]) <= now - timedelta(seconds=error)
               and now + timedelta(seconds=error) < ProcessClock._utc(release["valid_until"]),
               "managed-release-expired")

    def start_refresh(self):
        def run():
            while not self._stop.is_set():
                try:
                    if self._stop.wait(self.clock.refresh_delay()):
                        return
                    _, evidence = self.download.fetch()
                    self.clock.refresh(evidence)
                    self.check_release()
                except BaseException:
                    self.clock.invalidate()
                    return
        self._thread = threading.Thread(target=run, daemon=True, name="managed-clock")
        self._thread.start()

    def close(self):
        self._stop.set()
        thread = getattr(self, "_thread", None)
        if thread:
            thread.join(timeout=31)
        if self.materials:
            self.materials.close()
        self.download.close()


class GovernmentSecrets:
    """Same explicit existing UAMI, exact KV versions, no persistent secret cache."""

    def __init__(self, *, client_id, settings, clock):
        self.client_id, self.settings, self.clock = client_id, settings, clock
        self._validities = {}

    def secret(self, reference):
        from azure.identity import ManagedIdentityCredential
        from azure.keyvault.secrets import SecretClient
        from azure.core.pipeline.transport import RequestsTransport

        _check(type(reference) is str and re.fullmatch(
            r"https://[a-z0-9][a-z0-9-]{1,22}[a-z0-9]\.vault\.usgovcloudapi\.net"
            r"/secrets/[A-Za-z0-9-]{1,127}/[a-fA-F0-9]{32}", reference) is not None)
        url = urlsplit(reference)
        _, _, name, version = url.path.split("/")
        self.clock()
        with ManagedIdentityCredential(
            client_id=self.client_id, retry_total=0, connection_timeout=10, read_timeout=15,
            transport=RequestsTransport(use_env_settings=False),
        ) as identity, SecretClient(
            vault_url="https://" + url.netloc, credential=identity,
            transport=RequestsTransport(use_env_settings=False),
            retry_total=0, redirect_max=0, connection_timeout=10, read_timeout=15,
            logging_enable=False,
        ) as vault:
            secret = vault.get_secret(name, version)
        _check(secret.id == reference and secret.properties.version == version
               and secret.properties.enabled is not False
               and type(secret.value) is str and 0 < len(secret.value) <= 65536,
               "managed-secret-unavailable")
        now, error = self.clock()
        _check((secret.properties.not_before is None
                or secret.properties.not_before <= now - timedelta(seconds=error))
               and (secret.properties.expires_on is None
                    or now + timedelta(seconds=error + 60) < secret.properties.expires_on),
               "managed-secret-unavailable")
        self._validities[reference] = (secret.properties.not_before, secret.properties.expires_on)
        return secret.value

    def check_cached(self, reference):
        _check(reference in self._validities, "managed-secret-unavailable")
        start, end = self._validities[reference]
        now, error = self.clock()
        _check((start is None or start <= now - timedelta(seconds=error))
               and (end is None or now + timedelta(seconds=error) < end),
               "managed-secret-unavailable")

    def certificate_bundle(self, reference, expected_sha256):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        from delegated_identity import parse_certificate_credential

        bundle = self.secret(reference)
        certificates = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", bundle, re.S)
        keys = re.findall(
            r"-----BEGIN (?:RSA )?PRIVATE KEY-----.*?-----END (?:RSA )?PRIVATE KEY-----", bundle, re.S)
        _check(len(certificates) == len(keys) == 1, "managed-certificate-unavailable")
        certificate = x509.load_pem_x509_certificate(certificates[0].encode())
        now, error = self.clock()
        _check(certificate.fingerprint(hashes.SHA256()).hex() == expected_sha256
               and certificate.not_valid_before_utc <= now - timedelta(seconds=error)
               and now + timedelta(seconds=60 + error) < certificate.not_valid_after_utc,
               "managed-certificate-unavailable")
        credential = parse_certificate_credential(keys[0], certificates[0].encode())
        return credential, certificates[0], keys[0], certificate

    def certificate_credential(self):
        credential, _, _, _ = self.certificate_bundle(
            self.settings.certificate_secret_url, self.settings.certificate_sha256)
        return credential

    def cursor_key(self):
        value = self.secret(self.settings.cursor.secret_url)
        _check(len(value) <= 128, "managed-cursor-secret-invalid")
        key = base64.b64decode(value, validate=True)
        _check(32 <= len(key) <= 64 and base64.b64encode(key).decode("ascii") == value,
               "managed-cursor-secret-invalid")
        return key


def prepare_native_materials(materials):
    """Prepare exact retained captures; never queries/recalculates a source."""
    from managed_composition import NativeMaterials
    from managed_import import (
        CaptureAdmission, CapturedFloat64Fidelity, SourceMapping, prepare_dataset,
    )

    index = _closed(materials.json("materials-index"), (
        "format", "capture_manifest_sha256", "float64_fidelity_sha256", "sources"))
    _check(index["format"] == "ontology-managed-material-index-v1"
           and type(index["sources"]) is list and 1 <= len(index["sources"]) <= 8)
    admission = CaptureAdmission(manifest_sha256=index["capture_manifest_sha256"],
                                 float64_fidelity_sha256=index["float64_fidelity_sha256"])
    prepared, manifests, captures, verifiers = [], {}, {}, {}
    used = {"settings", "policy", "qualification", "binding", "packaging", "transport-qualification",
            "materials-index", "clock-source", "release"}
    for source in index["sources"]:
        _closed(source, ("source_uid", "mapping", "manifest", "captures",
                         "fidelity", "fidelity_capture"))
        uid = source["source_uid"]
        _check(type(uid) is str and uid not in manifests
               and source["mapping"] == "mapping/" + uid
               and source["manifest"] == "manifest/" + uid
               and type(source["captures"]) is dict and 1 <= len(source["captures"]) <= 64)
        mapping = SourceMapping.model_validate_json(materials.read(source["mapping"]))
        _check(mapping.source_uid == uid)
        raw_manifest = materials.read(source["manifest"])
        raw_captures = {}
        used.update((source["mapping"], source["manifest"]))
        for obj, logical_id in source["captures"].items():
            _check(logical_id == "capture/" + uid + "/" + obj)
            raw_captures[obj] = materials.read(logical_id)
            used.add(logical_id)
        verifier = None
        if source["fidelity"] is not None:
            _check(source["fidelity"] == "fidelity/" + uid
                   and source["fidelity_capture"] in raw_captures)
            verifier = CapturedFloat64Fidelity(
                raw_fidelity_evidence=materials.read(source["fidelity"]),
                raw_source_capture=raw_captures[source["fidelity_capture"]], admission=admission)
            used.add(source["fidelity"])
        else:
            _check(source["fidelity_capture"] is None)
        prepared.append(prepare_dataset(
            raw_manifest=raw_manifest, captures=raw_captures, mapping=mapping,
            float64_verifier=verifier, admission=admission))
        manifests[uid], captures[uid], verifiers[uid] = raw_manifest, raw_captures, verifier
    _check(used == set(materials._fds))
    # Inline bytes only. No Blob availability -> recovery-retention inference.
    return NativeMaterials(
        source_materials=tuple(prepared), raw_manifests=manifests, raw_captures=captures,
        float64_verifiers=verifiers, retained_capture_objects={}, capture_admission=admission)
