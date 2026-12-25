"""Independent ADR0008 offline regressions; NOT host or trust qualification.

Phase-one authorship: do not execute until the implementation-ready handoff.
Source children run from ontology/ (the artifact's top-level import layout).
No sys.path mutation, service, SQL connection, credential or private input is
used. Only test-generated files live beneath an owned 0700 temporary directory.
The server double drives the REAL enabled ASGI lifespan; Config, assembly,
Root, Budget, StartupGate, FileAudit and TLS construction are not replaced.
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import re
import shutil
import tomllib
import zipfile
from tempfile import TemporaryDirectory
import textwrap
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "ontology"


def _deny_network(event, args):
    # asyncio's local AF_UNIX self-pipe is not a network listener. Neither IP
    # sockets nor any bind/connect/name-resolution operation is permitted.
    if (event == "socket.__new__" and args[1] in (socket.AF_INET, socket.AF_INET6)
            or event in ("socket.bind", "socket.connect", "socket.getaddrinfo",
                         "socket.gethostbyname", "socket.gethostbyaddr")):
        raise AssertionError("offline-runtime-network-forbidden")


sys.addaudithook(_deny_network)

# Existing independent AF2 fixture helpers, not its TestClient/cloud setup.
# The audit hook is already active during these dependency imports.
from test_af2 import (  # noqa: E402
    TENANT, OPERATOR, EPOCH, certificate, hashed, make_root, public, rsa,
    serialization, signed, wire, x509, hashes, NameOID,
)


GUARD = r'''
import sys, socket, os, importlib.abc
violations = []
def forbidden(label):
    violations.append(label)
    raise AssertionError("offline-boundary-forbidden")
def audit(event, args):
    if (event == "socket.__new__" and args[1] in (socket.AF_INET, socket.AF_INET6)
        or event in ("socket.bind", "socket.connect", "socket.getaddrinfo",
                     "socket.gethostbyname", "socket.gethostbyaddr")):
        forbidden("network")
    if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"):
        forbidden("descendant-process")
sys.addaudithook(audit)
class NoIdentityDiscovery(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in ("azure", "msal"):
            forbidden("identity-discovery")
sys.meta_path.insert(0, NoIdentityDiscovery())
import json, asyncio, ssl
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
config_path = Path(sys.argv[1])
'''


CLIENT_GUARD = r'''
import httpx, pyodbc
from authority_foundation import transports
patches = [
    patch.object(httpx.Client, "__init__", side_effect=lambda *a, **k: forbidden("http")),
    patch.object(httpx.AsyncClient, "__init__", side_effect=lambda *a, **k: forbidden("http")),
    patch.object(pyodbc, "connect", side_effect=lambda *a, **k: forbidden("native-sql")),
    patch.object(pyodbc, "drivers", side_effect=lambda *a, **k: forbidden("native-probe")),
    patch.object(pyodbc, "dataSources", side_effect=lambda *a, **k: forbidden("native-probe")),
    patch.object(transports.Session, "__init__",
                 side_effect=lambda *a, **k: forbidden("request-session")),
    patch.object(transports.Tokens, "token",
                 side_effect=lambda *a, **k: forbidden("token")),
]
for p in patches:
    p.start()
'''


LIFECYCLE = r'''
import stat
import signal
from uuid import UUID
import certifi
import uvicorn
from authority_runtime.config import load, RuntimeFailure
from authority_runtime.custody import ReleaseIdentity
from authority_runtime.assembly import assemble
from authority_runtime.launcher import serve
from authority_foundation.config import StartupGate
from authority_foundation.custody import FileAudit
from authority_foundation.provider import Provider
from authority_foundation.transports import Session, authenticate

trace = []
class SyntheticTrust:
    """Finite typed test-only boundary, never production evidence."""
    def __init__(self):
        self.authorizations = self.closes = 0
        self.current = True
        self.error = 0.1
        self.shift = 0
        self.binding = None
    def prepare(self, binding):
        trace.append("prepare")
        self.binding = binding
        if scenario == "signal-prepare":
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        if scenario in ("stale-key-binding", "unqualified-system-clock"):
            raise RuntimeFailure("launch-refused", 4)
    def authorize_launch(self):
        trace.append("authorize")
        self.authorizations += 1
        if scenario == "post-claim-custody":
            self.current = False
        if scenario == "post-claim-window":
            self.shift = 7200
        return scenario != "authorization-denied"
    def custody_current(self):
        trace.append("custody")
        return self.current
    def clock(self):
        trace.append("clock")
        return datetime.now(timezone.utc) + timedelta(seconds=self.shift), self.error
    async def retain_genesis(self, checkpoint):
        forbidden("startup-genesis-retention")
    def close(self):
        trace.append("close")
        self.closes += 1
        if scenario == "close-uncertain":
            raise OSError("synthetic-close-failure")

cfg = load(config_path)
trust = SyntheticTrust()
if scenario == "clock-error":
    trust.error = 1.01
ca_path = cfg.envelope.tls.ca_bundle.path
# These are expressly synthetic identities, not observed native/runtime facts.
release = ReleaseIdentity(
    "1"*64, "2"*64, "3"*64, "4"*64,
    {"evidence": "synthetic-test-only",
     "ca_bundle": {"sha256": __import__("hashlib").sha256(cfg.ca_bundle).hexdigest()}},
)
if scenario == "env-start":
    os.environ[ssl_variable] = ssl_value
    with patch.object(certifi, "where", return_value=ca_path):
        try:
            assemble(cfg, trust=trust, release=release)
        except RuntimeFailure as failure:
            assert failure.status == 3
            assert failure.code == "outbound-trust-override-refused"
        else:
            raise AssertionError("startup-ssl-override-accepted")
    assert trust.binding is None and trust.authorizations == 0
    assert not Path(cfg.envelope.latch).exists()
    assert not violations
    raise SystemExit(0)
if scenario == "ca-real":
    # Real complete installed public CA bytes, not a trimmed/synthetic trust
    # bundle. No TLS handshake or native/outbound trust qualification follows.
    runtime = assemble(cfg, trust=trust, release=release)
else:
    with patch.object(certifi, "where", return_value=ca_path):
        runtime = assemble(cfg, trust=trust, release=release)
assert type(runtime.provider) is Provider
assert type(runtime.gate) is StartupGate
assert type(runtime.audit) is FileAudit
assert runtime.provider.root is runtime.root
assert runtime.provider.gate is runtime.gate
assert runtime.provider.audit is runtime.audit
assert runtime.provider.session_factory is Session
assert runtime.provider.authenticator is authenticate
assert runtime.app.state.provider is runtime.provider
assert runtime.app.dependency_overrides == {}
assert not runtime.provider.active
assert not Path(cfg.envelope.latch).exists()
assert Path(cfg.envelope.audit).read_bytes() == b""
assert trust.binding is None and trust.authorizations == 0
if scenario == "ca-real":
    assert len(cfg.ca_bundle) > 65536
    assert not violations
    raise SystemExit(0)

real_write, real_fsync = os.write, os.fsync
def is_file(fd, path):
    try:
        return os.fstat(fd).st_ino == os.stat(path).st_ino
    except FileNotFoundError:
        return False
def fault_write(fd, value):
    if is_file(fd, cfg.envelope.audit):
        trace.append("audit-write")
        if scenario == "audit-write":
            raise OSError("synthetic-audit-write")
    return real_write(fd, value)
def fault_fsync(fd):
    if is_file(fd, cfg.envelope.audit):
        trace.append("audit-fsync")
        if scenario == "audit-fsync":
            raise OSError("synthetic-audit-fsync")
    if is_file(fd, cfg.envelope.latch):
        trace.append("latch-fsync")
        if scenario == "partial-claim":
            raise OSError("synthetic-latch-fsync")
    return real_fsync(fd)

instances = []
real_server = uvicorn.Server
class ListenerBoundary:
    def __init__(self):
        self.closes = 0
    def close(self):
        self.closes += 1
        trace.append("listener-close")

class ServerBoundary:
    """No bind: only transport ownership is substituted, not app startup."""
    def __init__(self, options):
        instances.append(self)
        trace.append("server")
        self.config = options
        self.started = False
        self.should_exit = False
        self.force_exit = False
        self._captured_signals = []
        self.servers = [ListenerBoundary()]
        assert isinstance(options.ssl, ssl.SSLContext)
        assert options.ssl.minimum_version >= ssl.TLSVersion.TLSv1_2
        for name, value in {
            "workers": 1, "reload": False, "loop": "asyncio", "http": "h11",
            "ws": "none", "lifespan": "on", "proxy_headers": False,
            "access_log": False, "timeout_keep_alive": 0, "backlog": 1,
            "h11_max_incomplete_event_size": 32768,
            "timeout_graceful_shutdown": 60,
        }.items():
            assert getattr(options, name) == value, name
        assert not options.forwarded_allow_ips
        assert options.log_config is None
        assert options.ssl_certfile is None and options.ssl_keyfile is None
    async def shutdown(self, sockets=None):
        # Current uvicorn Server boundary; the real app task is driven below.
        self.should_exit = True
    capture_signals = real_server.capture_signals
    handle_exit = real_server.handle_exit
    async def serve(self):
        # Exercise the launcher's override of uvicorn's real signal replay
        # context, instead of bypassing that lifecycle with the transport mock.
        with self.capture_signals():
            return await self.exchange()
    async def exchange(self):
        if scenario == "server-no-startup":
            return  # Simulate uvicorn returning normally after refusal.
        queue = asyncio.Queue()
        queue.put_nowait({"type": "lifespan.startup"})
        startup = asyncio.Event()
        messages = []
        async def send(message):
            messages.append(message)
            if message["type"].startswith("lifespan.startup."):
                startup.set()
        app_task = asyncio.create_task(
            self.config.app({"type": "lifespan", "state": {}}, queue.get, send))
        try:
            await asyncio.wait_for(startup.wait(), 3)
            if messages[-1]["type"] == "lifespan.startup.failed":
                # The transport must close its lifespan exchange even when the
                # guard changes the app's complete message into a refusal.
                # The finally below sends shutdown and joins that same task.
                return
            assert messages[-1]["type"] == "lifespan.startup.complete"
            assert runtime.provider.active and runtime.gate.claimed
            assert trust.authorizations == 1
            assert Path(cfg.envelope.latch).is_file()
            trace.append("listener-boundary")
            self.started = True
            if scenario == "bind-failure":
                raise OSError("synthetic-bind-failure")
            if scenario == "cancelled":
                raise asyncio.CancelledError
            if scenario == "signal-serving":
                signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
                signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
                assert self.should_exit and not self.force_exit
            if scenario in ("idle-custody", "idle-clock", "idle-provider", "env-ongoing"):
                if scenario == "idle-custody":
                    trust.current = False
                elif scenario == "idle-clock":
                    trust.error = 2
                elif scenario == "idle-provider":
                    runtime.provider.quarantined = True
                else:
                    os.environ[ssl_variable] = ssl_value
                    from authority_foundation.config import Budget
                    try:
                        Budget(runtime.root, runtime.clock, runtime.gate).check()
                    except RuntimeFailure as failure:
                        assert failure.code == "outbound-trust-override-refused"
                    else:
                        raise AssertionError("ongoing-ssl-override-accepted")
                await asyncio.sleep(0.7)
                assert self.should_exit
                assert self.servers[0].closes >= 1
                assert runtime.provider.quarantined and not runtime.provider.active
        finally:
            if not app_task.done():
                queue.put_nowait({"type": "lifespan.shutdown"})
            await asyncio.gather(app_task, return_exceptions=True)

status = None
replays = []
def replay_signal(signum):
    # Substitute only OS signal delivery, not launcher/uvicorn signal ownership.
    # Replaying the actual default SIGTERM would kill the assertion process.
    assert trust.closes == 1
    assert not runtime.provider.active and runtime.provider.quarantined
    assert signal.getsignal(signum) == previous_signal_handler
    replays.append(signum)
    trace.append("signal-replay")
previous_signal_handler = signal.getsignal(signal.SIGTERM)
with patch.object(uvicorn, "Server", ServerBoundary), \
     patch.object(os, "write", fault_write), patch.object(os, "fsync", fault_fsync), \
     patch.object(signal, "raise_signal", replay_signal):
    try:
        status = asyncio.run(serve(runtime))
    except RuntimeFailure as failure:
        status = failure.status
assert status == (0 if scenario == "success" else 4), (scenario, status)
assert trust.closes == 1
assert not runtime.provider.active and runtime.provider.quarantined
assert trust.authorizations <= 1 and len(instances) <= 1
if "authorize" in trace:
    assert trace.index("prepare") < trace.index("audit-write")
    assert trace.index("audit-write") < trace.index("audit-fsync") < trace.index("authorize")
if "listener-boundary" in trace:
    assert trace.index("authorize") < trace.index("latch-fsync") < trace.index("listener-boundary")
if scenario in ("success", "partial-claim", "post-claim-custody", "post-claim-window",
                "bind-failure", "cancelled", "idle-custody", "idle-clock",
                "idle-provider", "close-uncertain", "signal-serving", "env-ongoing"):
    assert Path(cfg.envelope.latch).is_file()
    retained_latch = Path(cfg.envelope.latch).read_bytes()
    assert retained_latch
    # Fresh process admission cannot turn the persistent latch into a refund.
    try:
        load(config_path)
    except RuntimeFailure:
        pass
    else:
        raise AssertionError("consumed-latch-accepted")
    assert Path(cfg.envelope.latch).read_bytes() == retained_latch
else:
    assert not Path(cfg.envelope.latch).exists()
if scenario in ("post-claim-custody", "post-claim-window", "partial-claim"):
    assert "listener-boundary" not in trace
if scenario.startswith("tls-") or scenario in (
        "audit-write", "audit-fsync", "stale-key-binding", "unqualified-system-clock",
        "clock-error"):
    assert trust.authorizations == 0 and not instances
if scenario.startswith("signal-"):
    assert replays == [signal.SIGTERM]
    assert trace.index("close") < trace.index("signal-replay")
    if scenario == "signal-prepare":
        assert trust.authorizations == 0 and not instances
else:
    assert replays == []
if Path(cfg.envelope.audit).stat().st_size:
    for line in Path(cfg.envelope.audit).read_bytes().splitlines():
        record = json.loads(line)
        assert set(record) == {"correlation_id", "operation_id", "stage", "result", "events"}
        UUID(record["correlation_id"]); UUID(record["operation_id"])
        assert record["stage"] == "startup-preflight"
        assert record["events"] == 0
assert not violations
'''


class RuntimeFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = [rsa.generate_private_key(public_exponent=65537, key_size=3072)
                    for _ in range(8)]

    def setUp(self):
        # Unlike /tmp, every ancestor satisfies the protected directory rule.
        self.temp = TemporaryDirectory(prefix=".authority-runtime-tests-", dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.inputs = self.base / "inputs"
        self.state = self.base / "state"
        self.inputs.mkdir(mode=0o700)
        self.state.mkdir(mode=0o700)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.root = make_root(self.keys[:6], self.now)
        self.path = self.inputs / "deployment.json"
        self.manifest_path = self.inputs / "root.json"
        self.hash_path = self.inputs / "root.sha256"
        self.write(self.manifest_path, wire(self.root.manifest))
        self.write(self.hash_path, (self.root.manifest_hash + "\n").encode())
        self.write(self.state / "audit.jsonl", b"")
        self.envelope = {
            "format": "authority-witness-deployment-1",
            "mode": "genesis",
            "root_manifest": self.ref(self.manifest_path),
            "retained_root_hash": self.ref(self.hash_path),
            "signing_public_key": self.public_ref(self.root.signing_key, "signing.pem"),
            "approval_public_keys": {
                role: self.public_ref(key, role + ".pem")
                for role, key in self.root.approval_keys.items()
            },
            "human_signing_keys": [{
                "kid": "human-v1",
                "pem": self.ref(self.write(self.inputs / "human.pem",
                                          self.root.human_signing_keys["human-v1"])),
                "sha256": hashlib.sha256(self.root.human_signing_keys["human-v1"]).hexdigest(),
            }],
            "obo_client": self.client_ref(self.root.obo_client, "obo"),
            "witness_client": self.client_ref(self.root.witness_client, "witness"),
            "retained_genesis": None,
            "latch": str(self.state / "launch.latch"),
            "audit": str(self.state / "audit.jsonl"),
            "tls": self.tls_files(),
            "trust_adapter": "platform-custody-v1",
        }
        self.save()

    def write(self, path, value):
        path.write_bytes(value)
        path.chmod(0o600)
        return path

    @staticmethod
    def ref(path):
        return {"path": str(path)}

    def public_ref(self, key, name):
        return {
            "reference": key.reference,
            "pem": self.ref(self.write(self.inputs / name, key.pem)),
            "sha256": key.sha256,
        }

    def client_ref(self, client, name):
        return {
            "tenant_id": str(client.tenant_id), "client_id": str(client.client_id),
            "certificate": self.ref(self.write(self.inputs / (name + ".crt"),
                                               client.certificate_pem)),
            "private_key": self.ref(self.write(self.inputs / (name + ".key"),
                                               client.private_key_pem)),
            "certificate_sha256": client.certificate_sha256,
        }

    def tls_files(self, *, host=None, leaf_key=None, expired=False):
        ca_key, tls_key = self.keys[6], leaf_key or self.keys[7]
        ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-test-ca")])
        ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
              .public_key(ca_key.public_key()).serial_number(1001)
              .not_valid_before(self.now - timedelta(days=2))
              .not_valid_after(self.now + timedelta(days=2))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(False, False, False, False, False, True, True,
                                           False, False), critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
                             critical=False)
              .sign(ca_key, hashes.SHA256()))
        leaf = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,
                                                           "synthetic-test-tls")]))
                .issuer_name(ca_name).public_key(tls_key.public_key()).serial_number(1002)
                .not_valid_before(self.now - timedelta(days=1))
                .not_valid_after(self.now - timedelta(hours=1) if expired
                                 else self.now + timedelta(days=1))
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.SubjectAlternativeName([
                    x509.DNSName(host or self.root.api_host)]), critical=False)
                .add_extension(x509.KeyUsage(True, False, True, False, False, False,
                                             False, False, False), critical=True)
                .add_extension(x509.ExtendedKeyUsage([
                    x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(
                    ca_key.public_key()), critical=False)
                .sign(ca_key, hashes.SHA256()))
        return {
            "certificate_chain": self.ref(self.write(
                self.inputs / "tls-chain.pem", leaf.public_bytes(serialization.Encoding.PEM))),
            "private_key": self.ref(self.write(self.inputs / "tls.key", tls_key.private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()))),
            "ca_bundle": self.ref(self.write(self.inputs / "ca.pem",
                                            ca.public_bytes(serialization.Encoding.PEM))),
            "certificate_der_sha256": hashlib.sha256(
                leaf.public_bytes(serialization.Encoding.DER)).hexdigest(),
            "bind_ip": "127.0.0.1", "port": 18443,
        }

    def save(self, envelope=None):
        self.write(self.path, wire(self.envelope if envelope is None else envelope))

    def child(self, body, *, clients=True, cwd=SOURCE):
        # No inherited identity/proxy/UV/Python path settings. No network package
        # manager is invoked, and children cannot spawn other processes.
        env = {"PATH": os.defpath, "HOME": str(self.base), "PYTHONDONTWRITEBYTECODE": "1"}
        script = GUARD + (CLIENT_GUARD if clients else "") + textwrap.dedent(body)
        script += "\nassert not violations, 'forbidden-boundary-was-attempted'\n"
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, str(self.path)],
            cwd=cwd, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def rejected(self):
        audit_path = self.state / "audit.jsonl"
        audit_before = audit_path.read_bytes() if audit_path.exists() else None
        self.child("""
            from authority_runtime.config import load, RuntimeFailure
            try:
                load(config_path)
            except RuntimeFailure as failure:
                assert failure.status in (2, 4)
                import re
                assert re.fullmatch("[a-z][a-z0-9-]*", failure.code)
            else:
                raise AssertionError("invalid-protected-configuration-accepted")
        """)
        self.assertFalse((self.state / "launch.latch").exists())
        self.assertEqual(audit_path.read_bytes() if audit_path.exists() else None,
                         audit_before)


class RuntimeConfigurationTests(RuntimeFixture):
    def test_hostname_loader_preserves_new_dns_and_legacy_exact_pins(self):
        for host in ("witness.example", "witness-1.azurewebsites.us"):
            with self.subTest(host=host):
                manifest = copy.deepcopy(self.root.manifest)
                manifest["api_host"] = host
                self.write(self.manifest_path, wire(manifest))
                self.write(self.hash_path, (hashed("root", manifest) + "\n").encode())
                self.envelope["tls"] = self.tls_files(host=host)
                self.save()
                self.child("""
                    from authority_runtime.config import load
                    cfg = load(config_path)
                    expected = json.loads(config_path.read_bytes())
                    manifest = json.loads(Path(expected["root_manifest"]["path"]).read_bytes())
                    assert cfg.root.api_host == manifest["api_host"]
                    assert cfg.root.manifest == manifest
                    assert cfg.root.manifest_hash == Path(
                        expected["retained_root_hash"]["path"]).read_text().strip()
                    cfg.root.check()
                """)
                self.assertFalse((self.state / "launch.latch").exists())
                self.assertEqual((self.state / "audit.jsonl").read_bytes(), b"")

    def test_hostname_loader_rejects_repinned_malformed_names_without_launch(self):
        # Root tests own the grammar matrix; these distinguish actual loader
        # integration from an independent transport/schema-only validator.
        for host in ("witness.example:443", "-witness.azurewebsites.us"):
            with self.subTest(host=host):
                manifest = copy.deepcopy(self.root.manifest)
                manifest["api_host"] = host
                self.write(self.manifest_path, wire(manifest))
                self.write(self.hash_path, (hashed("root", manifest) + "\n").encode())
                self.child("""
                    from authority_runtime.config import load, RuntimeFailure
                    try:
                        load(config_path)
                    except RuntimeFailure as failure:
                        assert (failure.status, failure.code) == (2, "invalid-configuration")
                    else:
                        raise AssertionError("malformed-hostname-accepted")
                """)
                self.assertFalse((self.state / "launch.latch").exists())
                self.assertEqual((self.state / "audit.jsonl").read_bytes(), b"")

    def test_valid_genesis_load_is_detached_exact_and_inert(self):
        self.child("""
            from authority_runtime.config import load
            cfg = load(config_path)
            expected = json.loads(config_path.read_bytes())
            root_doc = json.loads(Path(expected["root_manifest"]["path"]).read_bytes())
            assert cfg.mode == "genesis"
            assert cfg.root.manifest == root_doc
            assert cfg.root.manifest_hash == Path(
                expected["retained_root_hash"]["path"]).read_text().strip()
            assert cfg.root.retained_genesis_checkpoint_hash is None
            cfg.root.check()
            for role, ref in expected["approval_public_keys"].items():
                assert cfg.root.approval_keys[role].reference == ref["reference"]
            assert set(cfg.root.human_signing_keys) == {"human-v1"}
            original = cfg.root.human_signing_keys["human-v1"]
            Path(expected["human_signing_keys"][0]["pem"]["path"]).write_bytes(b"changed")
            assert cfg.root.human_signing_keys["human-v1"] == original
        """)
        self.assertFalse((self.state / "launch.latch").exists())
        self.assertEqual((self.state / "audit.jsonl").read_bytes(), b"")

    def test_strict_closed_envelope_records_and_no_selectable_fallback(self):
        variants = [
            ("unknown-root", lambda d: d.update(unknown=True)),
            ("unknown-fileref", lambda d: d["root_manifest"].update(unknown=True)),
            ("unknown-public", lambda d: d["signing_public_key"].update(unknown=True)),
            ("unknown-client", lambda d: d["obo_client"].update(unknown=True)),
            ("unknown-human", lambda d: d["human_signing_keys"][0].update(unknown=True)),
            ("unknown-tls", lambda d: d["tls"].update(unknown=True)),
            ("bool-port", lambda d: d["tls"].update(port=True)),
            ("string-port", lambda d: d["tls"].update(port="18443")),
            ("low-port", lambda d: d["tls"].update(port=1023)),
            ("high-port", lambda d: d["tls"].update(port=65536)),
            ("dns-bind", lambda d: d["tls"].update(bind_ip="localhost")),
            ("ipv6-bind", lambda d: d["tls"].update(bind_ip="::1")),
            ("missing-mode", lambda d: d.pop("mode")),
            ("default-mode", lambda d: d.update(mode="auto")),
            ("mock", lambda d: d.update(trust_adapter="mock")),
            ("none", lambda d: d.update(trust_adapter="none")),
            ("plugin", lambda d: d.update(trust_adapter="os:system")),
            ("credential-chain", lambda d: d.update(credential="DefaultAzureCredential")),
            ("empty-humans", lambda d: d.update(human_signing_keys=[])),
            ("too-many-humans", lambda d: d.update(
                human_signing_keys=d["human_signing_keys"] * 17)),
            ("relative-path", lambda d: d["root_manifest"].update(path="root.json")),
            ("url-path", lambda d: d["root_manifest"].update(path="https://invalid/root")),
            ("dotdot", lambda d: d["root_manifest"].update(
                path=str(self.inputs) + "/../inputs/root.json")),
        ]
        for name, mutate in variants:
            with self.subTest(case=name):
                document = copy.deepcopy(self.envelope)
                mutate(document)
                self.save(document)
                self.rejected()

    def test_json_duplicate_nonfinite_size_depth_string_and_utf8_bounds(self):
        original = wire(self.envelope)
        cases = {
            "duplicate-envelope": b'{"mode":"established",' + original[1:],
            "duplicate-nested": original.replace(
                b'"port":18443', b'"port":18443,"port":18443'),
            "nan": original.replace(b'"port":18443', b'"port":NaN'),
            "infinity": original.replace(b'"port":18443', b'"port":Infinity'),
            "oversize": original + b" " * 65537,
            "depth": b'{"nested":' + b"[" * 13 + b"0" + b"]" * 13 + b"}",
            "long-string": original.replace(b'"human-v1"', b'"' + b"x" * 1025 + b'"'),
            "invalid-utf8": b"\xff" + original,
        }
        for name, raw in cases.items():
            with self.subTest(case=name):
                self.write(self.path, raw)
                self.rejected()

    def test_root_is_closed_bounded_and_uses_domain_digest_not_file_hash(self):
        original = wire(self.root.manifest)
        cases = [
            original[:-1] + b',"unknown":true}',
            b'{"tenant_id":"' + str(TENANT).encode() + b'",' + original[1:],
            original + b" " * 65537,
        ]
        for raw in cases:
            with self.subTest(case="root-json"):
                self.write(self.manifest_path, raw)
                self.rejected()
        self.write(self.manifest_path, original)
        for retained in (
            hashlib.sha256(original).hexdigest().encode(),
            self.root.manifest_hash.upper().encode(),
            (self.root.manifest_hash + "\n\n").encode(),
            wire({"sha256": self.root.manifest_hash}),
        ):
            with self.subTest(case="retained-hash"):
                self.write(self.hash_path, retained)
                self.rejected()

    def test_exact_key_reference_fingerprint_client_and_human_set_pins(self):
        for path, value in [
            (("signing_public_key", "reference"), "different-version"),
            (("signing_public_key", "sha256"), "f" * 64),
            (("approval_public_keys", "security-approver", "reference"), "different-version"),
            (("approval_public_keys", "records-approver", "sha256"), "e" * 64),
            (("obo_client", "client_id"), str(OPERATOR)),
            (("obo_client", "tenant_id"), str(EPOCH)),
            (("witness_client", "certificate_sha256"), "d" * 64),
            (("human_signing_keys", 0, "kid"), "unretained-kid"),
            (("human_signing_keys", 0, "sha256"), "c" * 64),
        ]:
            with self.subTest(field=path):
                d = copy.deepcopy(self.envelope)
                target = d
                for part in path[:-1]:
                    target = target[part]
                target[path[-1]] = value
                self.save(d)
                self.rejected()
        for extra in ("duplicate", "extra"):
            with self.subTest(case=extra):
                d = copy.deepcopy(self.envelope)
                human = copy.deepcopy(d["human_signing_keys"][0])
                if extra == "extra":
                    human["kid"] = "human-unretained"
                d["human_signing_keys"].append(human)
                self.save(d)
                self.rejected()

    def test_exact_pem_bytes_and_client_private_key_match_are_not_repaired(self):
        self.write(self.inputs / "human.pem", self.root.human_signing_keys["human-v1"] + b"\n")
        self.rejected()
        self.write(self.inputs / "human.pem", self.root.human_signing_keys["human-v1"])
        self.write(self.inputs / "obo.key", self.root.witness_client.private_key_pem)
        self.rejected()

    def test_five_crypto_identities_remain_distinct_even_with_consistent_local_pins(self):
        d = copy.deepcopy(self.envelope)
        d["approval_public_keys"]["records-approver"] = copy.deepcopy(
            d["approval_public_keys"]["security-approver"])
        manifest = copy.deepcopy(self.root.manifest)
        manifest["approval_keys"]["records-approver"] = copy.deepcopy(
            manifest["approval_keys"]["security-approver"])
        self.write(self.manifest_path, wire(manifest))
        self.write(self.hash_path, hashed("root", manifest).encode())
        self.save(d)
        self.rejected()

    def test_genesis_requires_null_and_established_requires_external_canonical_checkpoint(self):
        for mode, value in (("established", None),
                            ("genesis", self.ref(self.inputs / "genesis.json")),
                            ("established", self.ref(self.inputs / "genesis.json"))):
            with self.subTest(mode=mode, provided=value is not None):
                self.write(self.inputs / "genesis.json", b'{"checkpoint_hash":"' + b"a"*64 + b'"}')
                d = copy.deepcopy(self.envelope)
                d.update(mode=mode, retained_genesis=value)
                self.save(d)
                self.rejected()

    def test_symlink_hardlink_fifo_and_writable_inputs_fail_without_side_effects(self):
        original = self.manifest_path.read_bytes()
        attacks = []
        symlink = self.inputs / "symlink.json"
        symlink.symlink_to(self.manifest_path)
        attacks.append(symlink)
        hardlink = self.inputs / "hardlink.json"
        os.link(self.manifest_path, hardlink)
        attacks.append(hardlink)
        fifo = self.inputs / "fifo"
        os.mkfifo(fifo, 0o600)
        attacks.append(fifo)
        writable = self.write(self.inputs / "writable.json", original)
        writable.chmod(0o622)
        attacks.append(writable)
        for target in attacks:
            with self.subTest(kind=target.name):
                d = copy.deepcopy(self.envelope)
                d["root_manifest"] = self.ref(target)
                self.save(d)
                self.rejected()

    def test_symlink_directory_private_permissions_and_state_aliases_fail(self):
        linked_dir = self.base / "linked"
        linked_dir.symlink_to(self.inputs, target_is_directory=True)
        d = copy.deepcopy(self.envelope)
        d["root_manifest"] = self.ref(linked_dir / "root.json")
        self.save(d)
        self.rejected()
        self.save()
        (self.inputs / "obo.key").chmod(0o640)
        self.rejected()
        (self.inputs / "obo.key").chmod(0o600)
        for change in (
            {"latch": self.envelope["audit"]},
            {"audit": str(self.manifest_path)},
            {"latch": str(self.inputs / "latch")},
        ):
            with self.subTest(case=tuple(change)):
                self.save({**self.envelope, **change})
                self.rejected()

    def test_preexisting_latch_missing_audit_and_unsafe_parents_are_not_repaired(self):
        latch = self.write(self.state / "launch.latch", b"consumed")
        self.child("""
            from authority_runtime.config import load, RuntimeFailure
            try:
                load(config_path)
            except RuntimeFailure:
                pass
            else:
                raise AssertionError("preexisting-latch-accepted")
        """)
        self.assertEqual(latch.read_bytes(), b"consumed")
        latch.unlink()  # Fixture isolation only, never runtime cleanup.
        audit = self.state / "audit.jsonl"
        audit.unlink()
        self.rejected()
        self.assertFalse(audit.exists())
        self.write(audit, b"")
        for parent, mode in ((self.state, 0o750), (self.inputs, 0o770)):
            with self.subTest(parent=parent.name):
                parent.chmod(mode)
                self.rejected()
                parent.chmod(0o700)

    def test_size_change_or_inode_replacement_during_held_descriptor_read_fails(self):
        for race in ("replace", "grow"):
            with self.subTest(race=race):
                self.write(self.manifest_path, wire(self.root.manifest))
                self.child(f"""
                    from authority_runtime.config import load, RuntimeFailure
                    target = Path(json.loads(config_path.read_bytes())["root_manifest"]["path"])
                    inode = target.stat().st_ino
                    original_read = os.read
                    triggered = False
                    def racing_read(fd, count):
                        global triggered
                        if not triggered and os.fstat(fd).st_ino == inode:
                            triggered = True
                            if {race!r} == "replace":
                                replacement = target.with_name("replacement.json")
                                replacement.write_bytes(target.read_bytes())
                                replacement.chmod(0o600)
                                os.replace(replacement, target)
                            else:
                                with target.open("ab") as stream:
                                    stream.write(b" ")
                        return original_read(fd, count)
                    with patch.object(os, "read", racing_read):
                        try:
                            load(config_path)
                        except RuntimeFailure:
                            pass
                        else:
                            raise AssertionError("unstable-file-accepted")
                    assert triggered
                """)

    def test_changed_protected_parent_after_validation_refuses_assembly_preparation(self):
        self.child("""
            from authority_runtime.config import load, RuntimeFailure
            cfg = load(config_path)
            parent = config_path.parent
            parent.rename(parent.with_name("old-inputs"))
            parent.mkdir(mode=0o700)
            try:
                cfg.files.recheck()
            except (RuntimeFailure, OSError):
                pass
            else:
                raise AssertionError("replaced-parent-accepted")
        """)


class RuntimeCliTests(RuntimeFixture):
    def test_import_help_and_version_do_not_import_server_native_or_read_configuration(self):
        self.child("""
            class InertImports(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.split(".")[0] in (
                            "uvicorn", "pyodbc", "httpx", "azure", "msal",
                            "authority_foundation"):
                        forbidden("help-import")
            sys.meta_path.insert(0, InertImports())
            import authority_runtime
            from authority_runtime.__main__ import main
            def no_read(*args, **kwargs):
                forbidden("configuration-read")
            with patch.object(Path, "read_bytes", no_read), \
                 patch.object(Path, "read_text", no_read):
                assert main(["--help"]) == 0
                assert main(["--version"]) == 0
        """, clients=False)
        self.assertFalse((self.state / "launch.latch").exists())

    def test_no_production_adapter_is_nonzero_redacted_before_any_launch(self):
        result = self.child("""
            from authority_runtime.launcher import main
            assert main(["--config", str(config_path)]) == 3
        """)
        self.assertEqual(result.stderr.strip(), "trusted-integration-unavailable")
        self.assertEqual(result.stdout, "")
        self.assertFalse((self.state / "launch.latch").exists())
        self.assertEqual((self.state / "audit.jsonl").read_bytes(), b"")

    def test_cli_no_environment_plugin_importstring_or_serve_override(self):
        self.child("""
            from authority_runtime.__main__ import main
            os.environ["AUTHORITY_CONFIG"] = str(config_path)
            os.environ["AUTHORITY_TRUST_ADAPTER"] = "mock"
            os.environ["UVICORN_WORKERS"] = "8"
            for argv in ([], ["--config"], ["--config", "relative.json"],
                         ["authority_runtime.api:app"], ["--mock"],
                         ["--config", str(config_path), "--workers", "2"],
                         ["--config", str(config_path), "--reload"],
                         ["--config", str(config_path), "--trust-adapter", "os:system"]):
                assert main(argv) == 2, argv
        """)
        self.assertFalse((self.state / "launch.latch").exists())
        self.assertEqual((self.state / "audit.jsonl").read_bytes(), b"")


class RuntimeLifespanTests(RuntimeFixture):
    def lifecycle(self, scenario):
        self.child("scenario = " + repr(scenario) + "\n" + LIFECYCLE)

    def test_real_assembly_enabled_lifespan_tls_fixed_server_and_persistent_latch(self):
        self.lifecycle("success")

    def test_missing_current_key_binding_and_system_clock_qualification_stop_preclaim(self):
        for scenario in ("stale-key-binding", "unqualified-system-clock", "clock-error"):
            with self.subTest(scenario=scenario):
                self.lifecycle(scenario)

    def test_audit_write_and_fsync_failure_precede_authorization_and_never_retry(self):
        for scenario in ("audit-write", "audit-fsync"):
            with self.subTest(scenario=scenario):
                self.lifecycle(scenario)
                self.write(self.state / "audit.jsonl", b"")

    def test_authorization_denial_never_claims_local_latch(self):
        self.lifecycle("authorization-denied")

    def test_partial_claim_failure_cleans_provider_and_trust_but_retains_latch(self):
        self.lifecycle("partial-claim")

    def test_postclaim_custody_and_window_failure_never_reach_listener(self):
        # Independent test-owned state per subcase; the runtime cannot reset it.
        for scenario in ("post-claim-custody", "post-claim-window"):
            with self.subTest(scenario=scenario):
                state = self.base / scenario
                state.mkdir(mode=0o700)
                self.write(state / "audit.jsonl", b"")
                self.envelope.update(audit=str(state / "audit.jsonl"),
                                     latch=str(state / "launch.latch"))
                self.save()
                self.lifecycle(scenario)

    def test_bind_failure_cleans_up_without_retry_or_refund(self):
        self.lifecycle("bind-failure")

    def test_cancellation_after_claim_cleans_up_without_refund(self):
        self.lifecycle("cancelled")

    def test_server_returning_normally_without_lifespan_is_not_success(self):
        self.lifecycle("server-no-startup")

    def test_trust_cleanup_uncertainty_is_not_success(self):
        self.lifecycle("close-uncertain")

    def test_idle_custody_clock_or_provider_quarantine_closes_admission(self):
        for scenario in ("idle-custody", "idle-clock", "idle-provider"):
            with self.subTest(scenario=scenario):
                state = self.base / scenario
                state.mkdir(mode=0o700)
                self.write(state / "audit.jsonl", b"")
                self.envelope.update(audit=str(state / "audit.jsonl"),
                                     latch=str(state / "launch.latch"))
                self.save()
                self.lifecycle(scenario)

    def test_tls_wrong_san_fails_before_external_authorization(self):
        self.envelope["tls"] = self.tls_files(host="other.azurewebsites.us")
        self.save()
        self.lifecycle("tls-san")

    def test_tls_expiry_fails_before_external_authorization(self):
        self.envelope["tls"] = self.tls_files(expired=True)
        self.save()
        self.lifecycle("tls-expiry")

    def test_tls_untrusted_chain_fails_before_external_authorization(self):
        # Preserve the valid leaf/key/SAN/fingerprint. Only its trust anchor
        # changes, so rejection requires actual certificate-chain verification.
        key = self.keys[0]
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-unrelated-ca")])
        ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
              .public_key(key.public_key()).serial_number(2001)
              .not_valid_before(self.now - timedelta(days=2))
              .not_valid_after(self.now + timedelta(days=2))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(False, False, False, False, False, True, True,
                                           False, False), critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
                             critical=False)
              .sign(key, hashes.SHA256()))
        self.write(self.inputs / "ca.pem", ca.public_bytes(serialization.Encoding.PEM))
        self.lifecycle("tls-chain")

    def test_tls_private_key_mismatch_fails_before_external_authorization(self):
        self.write(self.inputs / "tls.key", self.root.obo_client.private_key_pem)
        self.lifecycle("tls-key")

    def test_tls_der_fingerprint_mismatch_fails_before_external_authorization(self):
        self.envelope["tls"]["certificate_der_sha256"] = "f" * 64
        self.save()
        self.lifecycle("tls-pin")

    def test_tls_credential_reuse_fails_even_with_a_valid_chain_san_and_fingerprint(self):
        self.envelope["tls"] = self.tls_files(leaf_key=self.keys[4])
        self.save()
        self.lifecycle("tls-reuse")

    def test_complete_real_ca_bundle_above_64k_loads_and_assembles_without_trimming(self):
        import certifi
        raw = Path(certifi.where()).read_bytes()
        self.assertGreater(len(raw), 65536)
        self.assertLessEqual(len(raw), 524288)
        self.write(self.inputs / "ca.pem", raw)
        self.lifecycle("ca-real")

    def test_only_ca_bundle_limit_is_512k_other_pems_stay_64k(self):
        self.write(self.inputs / "ca.pem", b"x" * 524289)
        self.rejected()
        self.envelope["tls"] = self.tls_files()
        self.save()
        self.write(self.inputs / "human.pem",
                   self.root.human_signing_keys["human-v1"] + b"\n" * 65537)
        self.rejected()

    def test_ssl_cert_file_and_dir_even_empty_are_denied_before_assembly_or_session(self):
        for variable in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
            for value in ("", "/synthetic/untrusted/not-read"):
                with self.subTest(variable=variable, empty=not value):
                    self.child(f"scenario = 'env-start'\nssl_variable = {variable!r}\n"
                               f"ssl_value = {value!r}\n" + LIFECYCLE)

    def test_ssl_cert_file_and_dir_even_empty_stop_budget_and_idle_admission(self):
        for index, (variable, value) in enumerate((
                ("SSL_CERT_FILE", ""), ("SSL_CERT_DIR", ""),
                ("SSL_CERT_FILE", "/synthetic/untrusted/not-read"),
                ("SSL_CERT_DIR", "/synthetic/untrusted/not-read"))):
            with self.subTest(variable=variable, empty=not value):
                state = self.base / ("ssl-state-" + str(index))
                state.mkdir(mode=0o700)
                self.write(state / "audit.jsonl", b"")
                self.envelope.update(audit=str(state / "audit.jsonl"),
                                     latch=str(state / "launch.latch"))
                self.save()
                self.child(f"scenario = 'env-ongoing'\nssl_variable = {variable!r}\n"
                           f"ssl_value = {value!r}\n" + LIFECYCLE)

    def test_sigterm_during_prepare_or_serving_replays_only_after_provider_and_trust_cleanup(self):
        for scenario in ("signal-prepare", "signal-serving"):
            with self.subTest(scenario=scenario):
                self.lifecycle(scenario)


# Deliberately independent of build.INVENTORY and build.dependencies. A new
# dependency/marker or application module requires an explicit test update and
# independent review, rather than automatically blessing the implementation.
ARCHIVE_FILES = {
    "__main__.py",
    *(f"authority_runtime/{name}.py" for name in (
        "__init__", "__main__", "config", "assembly", "custody", "launcher")),
    *(f"authority_foundation/{name}.py" for name in (
        "__init__", "api", "config", "contracts", "custody", "provider",
        "transports", "verification")),
}
SELECTED_DEPENDENCIES = {
    "annotated-doc", "annotated-types", "anyio", "certifi", "cffi", "click",
    "cryptography", "fastapi", "h11", "httpcore", "httpx", "idna",
    "opentelemetry-api", "pycparser", "pydantic", "pydantic-core", "pyjwt",
    "pyodbc", "starlette", "typing-extensions", "typing-inspection", "uvicorn",
}


class RuntimeArchiveTests(RuntimeFixture):
    def setUp(self):
        super().setUp()
        # A genuine outside-checkout working directory, with a secure parent
        # chain. No artifact/helper source is put on sys.path or PYTHONPATH.
        self.outside = TemporaryDirectory(prefix=".authority-runtime-tests-", dir=ROOT.parent)
        self.addCleanup(self.outside.cleanup)
        self.outside_path = Path(self.outside.name)
        self.stage = self.base / "source"
        self.stage.mkdir(mode=0o700)
        for package in ("authority_runtime", "authority_foundation"):
            (self.stage / package).mkdir(mode=0o700)
        for name in ARCHIVE_FILES - {"__main__.py"}:
            shutil.copyfile(SOURCE / name, self.stage / name)
        for name in ("authority_runtime/build.py", "pyproject.toml", "uv.lock"):
            shutil.copyfile(SOURCE / name, self.stage / name)
        lock = tomllib.loads((self.stage / "uv.lock").read_text())
        self.packages = {item["name"]: item for item in lock["package"]}
        artifacts = []
        for name in sorted(SELECTED_DEPENDENCIES):
            item = self.packages[name]
            candidates = []
            for wheel in item.get("wheels", []):
                filename = wheel["url"].rsplit("/", 1)[-1]
                if (filename.endswith("-py3-none-any.whl")
                        or re.search(
                            r"-(?:cp313-cp313|cp3(?:[2-9]|1[0-3])-abi3)"
                            r"-manylinux[^/]*x86_64\.whl$", filename)):
                    candidates.append((filename, wheel["hash"].removeprefix("sha256:")))
            self.assertTrue(candidates, "selected lock lacks a target artifact for " + name)
            filename, fingerprint = sorted(candidates)[0]
            artifacts.append({"name": name, "version": item["version"],
                              "filename": filename, "sha256": fingerprint})
        synthetic = hashlib.sha256(b"synthetic-test-only-NOT-native-evidence").hexdigest()
        self.profile = {
            "format": "authority-witness-runtime-profile-1", "evidence": "synthetic",
            "target": {"os": "linux", "architecture": "x86_64", "implementation": "CPython"},
            "python": {"version": "3.13.99", "sha256": synthetic},
            "unixodbc": {"version": "2.3.0", "sha256": synthetic},
            "odbc_driver": {"name": "msodbcsql18", "version": "18.0.0",
                            "sha256": synthetic},
            "native_libraries": [{"name": "synthetic-native-test-only",
                                  "version": "0.0.0", "sha256": synthetic}],
            "ca_bundle": {"name": "synthetic-ca-test-only", "version": "0.0.0",
                          "sha256": hashlib.sha256(
                              (self.inputs / "ca.pem").read_bytes()).hexdigest()},
            # Lock metadata is not evidence that these wheels are cached,
            # installed, or compatible with the actual aarch64 test host.
            "python_artifacts": artifacts,
        }
        self.profile_path = self.write(self.base / "synthetic-profile.json", wire(self.profile))

    def build(self, *, reject=False, name="release"):
        output = self.outside_path / name
        output.mkdir(mode=0o700)
        self.child(f"""
            class StdlibBuildOnly(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.split(".")[0] in (
                            "pydantic", "fastapi", "httpx", "pyodbc", "cryptography",
                            "jwt", "uvicorn", "azure", "msal", "authority_foundation"):
                        forbidden("builder-dependency-import")
            sys.meta_path.insert(0, StdlibBuildOnly())
            from authority_runtime.build import build
            try:
                build(runtime_profile=Path({str(self.profile_path)!r}),
                      output=Path({str(output)!r}), source=Path({str(self.stage)!r}))
            except Exception:
                if not {reject!r}:
                    raise
            else:
                assert not {reject!r}, "unsafe-build-input-accepted"
        """, clients=False)
        if reject:
            self.assertEqual(list(output.iterdir()), [])
        return output

    def test_exact_inventory_excludes_secrets_tests_native_sql_and_unrelated_trees(self):
        # Excluded synthetic sentinel contents must never enter the archive.
        sentinel = b"synthetic-excluded-marker-not-a-credential"
        for relative in (
            "authority_foundation/journal.sql", "authority_foundation/test_excluded.py",
            "authority_runtime/test_excluded.py", ".git/config", ".local/ignored.json",
            "web/dist/index.html", "foundry/service/hosted.py",
            "authority_runtime/__pycache__/cached.pyc", "private.key",
        ):
            target = self.stage / relative
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.write(target, sentinel)
        output = self.build()
        self.assertEqual({p.name for p in output.iterdir()}, {
            "authority-witness.pyz", "requirements-runtime.txt", "build-manifest.json",
            "deployment.example.json", "RUNTIME-PREREQUISITES.txt",
        })
        with zipfile.ZipFile(output / "authority-witness.pyz") as archive:
            self.assertEqual(set(archive.namelist()), ARCHIVE_FILES)
            self.assertEqual(len(archive.namelist()), len(ARCHIVE_FILES))
            for name in ARCHIVE_FILES:
                raw = archive.read(name)
                self.assertNotIn(sentinel, raw)
                if name != "__main__.py":
                    self.assertEqual(raw, (self.stage / name).read_bytes())

    def test_dependency_hashlock_is_exact_selected_closure_not_entire_lock(self):
        output = self.build()
        raw = (output / "requirements-runtime.txt").read_text()
        self.assertIn("--require-hashes", raw)
        self.assertIn("--only-binary=:all:", raw)
        pins = {}
        for line in raw.splitlines():
            if not line or line.startswith(("#", "--")):
                continue
            match = re.fullmatch(r"([a-z0-9-]+)==([^ ]+) --hash=sha256:([a-f0-9]{64})", line)
            self.assertIsNotNone(match, "non-hash-locked runtime requirement")
            name, version, fingerprint = match.groups()
            self.assertNotIn(name, pins)
            pins[name] = (version, fingerprint)
        self.assertEqual(set(pins), SELECTED_DEPENDENCIES)
        self.assertEqual(pins["uvicorn"][0], "0.56.0")
        for artifact in self.profile["python_artifacts"]:
            self.assertEqual(pins[artifact["name"]], (artifact["version"], artifact["sha256"]))
        self.assertNotIn("azure-identity", pins)
        self.assertNotIn("jsonschema", pins)

    def test_manifest_binds_actual_archive_source_recipe_lock_profile_and_sibling_bytes(self):
        output = self.build()
        manifest = json.loads((output / "build-manifest.json").read_bytes())
        self.assertEqual(manifest["evidence"], "synthetic")
        self.assertEqual(manifest["status"], "constructed-launch-blocked")
        self.assertEqual(manifest["native_reconciliation"], "not-performed-by-builder")
        self.assertEqual(manifest["source_identity"], "content-addressed-worktree-not-a-merged-sha")
        for field, path in (
            ("archive_sha256", output / "authority-witness.pyz"),
            ("requirements_sha256", output / "requirements-runtime.txt"),
            ("deployment_example_sha256", output / "deployment.example.json"),
            ("prerequisites_sha256", output / "RUNTIME-PREREQUISITES.txt"),
            ("recipe_sha256", self.stage / "authority_runtime/build.py"),
            ("lock_sha256", self.stage / "uv.lock"),
            ("pyproject_sha256", self.stage / "pyproject.toml"),
            ("runtime_profile_input_sha256", self.profile_path),
        ):
            self.assertEqual(manifest[field], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(manifest["runtime_profile"], self.profile)
        self.assertEqual(manifest["runtime_profile_sha256"],
                         hashlib.sha256(wire(self.profile)).hexdigest())
        sources = {name: hashlib.sha256((self.stage / name).read_bytes()).hexdigest()
                   for name in sorted(ARCHIVE_FILES - {"__main__.py"})}
        self.assertEqual(manifest["sources"], sources)
        self.assertEqual(manifest["source_sha256"], hashlib.sha256(wire(sources)).hexdigest())
        with zipfile.ZipFile(output / "authority-witness.pyz") as archive:
            self.assertEqual(manifest["archive_inventory"], {
                name: hashlib.sha256(archive.read(name)).hexdigest() for name in ARCHIVE_FILES})
        for name in ("build-manifest.json", "deployment.example.json",
                     "requirements-runtime.txt", "RUNTIME-PREREQUISITES.txt"):
            raw = (output / name).read_bytes()
            self.assertNotIn(str(ROOT).encode(), raw)
            self.assertNotIn(str(self.outside_path).encode(), raw)
            self.assertNotIn(b"BEGIN PRIVATE KEY", raw)
        self.assertIn(b"blocked", (output / "RUNTIME-PREREQUISITES.txt").read_bytes())

    def test_build_is_deterministic_and_changed_worktree_bytes_are_not_labeled_merged_sha(self):
        first = self.build(name="first")
        second = self.build(name="second")
        for product in first.iterdir():
            self.assertEqual(product.read_bytes(), (second / product.name).read_bytes())
        changed = self.stage / "authority_foundation/provider.py"
        self.write(changed, changed.read_bytes() + b"\n# synthetic test-only source delta\n")
        third = self.build(name="third")
        a = json.loads((first / "build-manifest.json").read_bytes())
        b = json.loads((third / "build-manifest.json").read_bytes())
        self.assertNotEqual(a["archive_sha256"], b["archive_sha256"])
        self.assertNotEqual(a["source_sha256"], b["source_sha256"])
        self.assertEqual(b["source_identity"], "content-addressed-worktree-not-a-merged-sha")

    def test_missing_source_module_fails_instead_of_building_a_partial_runtime(self):
        (self.stage / "authority_runtime/assembly.py").unlink()
        self.build(reject=True)

    def test_extra_runtime_module_fails_instead_of_expanding_inventory(self):
        self.write(self.stage / "authority_runtime/unreviewed_plugin.py", b"unreviewed = True\n")
        self.build(reject=True)

    def test_symlink_source_module_fails(self):
        target = self.stage / "authority_foundation/provider.py"
        retained = self.base / "provider-source.py"
        target.rename(retained)
        target.symlink_to(retained)
        self.build(reject=True)

    def test_symlink_source_directory_fails(self):
        target = self.stage / "authority_foundation"
        retained = self.base / "foundation-source"
        target.rename(retained)
        target.symlink_to(retained, target_is_directory=True)
        self.build(reject=True)

    def test_changed_build_recipe_is_not_attested_by_a_different_executed_recipe(self):
        path = self.stage / "authority_runtime/build.py"
        self.write(path, path.read_bytes() + b"\n# synthetic recipe change\n")
        self.build(reject=True)

    def test_incomplete_native_profile_is_not_filled_by_host_probes_or_downloads(self):
        self.profile.pop("native_libraries")
        self.write(self.profile_path, wire(self.profile))
        self.build(reject=True)

    def test_profile_cannot_substitute_unlocked_wheel_or_smuggle_private_path(self):
        valid_hash = self.profile["python_artifacts"][0]["sha256"]
        self.profile["python_artifacts"][0]["sha256"] = "0" * 64
        self.write(self.profile_path, wire(self.profile))
        self.build(reject=True, name="bad-wheel")
        self.profile["python_artifacts"][0]["sha256"] = valid_hash
        self.profile["private_path"] = "/synthetic/private/not-read"
        self.write(self.profile_path, wire(self.profile))
        self.build(reject=True, name="extra-profile")

    def test_outside_checkout_extracted_help_import_and_real_mocked_server_assembly(self):
        output = self.build()
        extracted = self.outside_path / "extracted"
        extracted.mkdir(mode=0o700)
        with zipfile.ZipFile(output / "authority-witness.pyz") as archive:
            self.assertEqual(set(archive.namelist()), ARCHIVE_FILES)
            archive.extractall(extracted)
        self.child(f"""
            class NoRuntimeForHelp(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.split(".")[0] in (
                            "authority_foundation", "uvicorn", "pyodbc", "httpx"):
                        forbidden("extracted-help-import")
            sys.meta_path.insert(0, NoRuntimeForHelp())
            import authority_runtime
            from authority_runtime.__main__ import main
            assert Path(authority_runtime.__file__).is_relative_to(Path({str(extracted)!r}))
            assert not Path.cwd().is_relative_to(Path({str(ROOT)!r}))
            assert "ontology" not in sys.modules
            assert main(["--help"]) == 0
            assert main(["--version"]) == 0
        """, clients=False, cwd=extracted)
        self.child(
            "scenario = 'success'\n" + LIFECYCLE + f"""
assert Path(sys.modules["authority_runtime.assembly"].__file__).is_relative_to(
    Path({str(extracted)!r}))
assert Path(sys.modules["authority_foundation.provider"].__file__).is_relative_to(
    Path({str(extracted)!r}))
assert "ontology" not in sys.modules
""", cwd=extracted)
