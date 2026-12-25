"""Real provider composition with no request session construction or probes."""

import hashlib
import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from authority_foundation.api import create_app
from authority_foundation.config import Budget, StartupGate
from authority_foundation.contracts import canonical
from authority_foundation.custody import FileAudit
from authority_foundation.provider import Provider

from .config import CA_BUNDLE_LIMIT, ValidatedDeployment, check
from .custody import LaunchBinding, ReleaseIdentity, TrustedRuntime, release_identity


def bounded(call, *args):
    started = time.monotonic()
    result = call(*args)
    check(time.monotonic() - started <= 1, "trusted-integration-timeout", 4)
    return result


def check_outbound_environment():
    # Session's explicit HTTPX transport retains its own trust_env default.
    # Reject even empty overrides; never read/log values or mutate environment.
    check(not any(name in os.environ for name in ("SSL_CERT_FILE", "SSL_CERT_DIR")),
          "outbound-trust-override-refused", 3)


@dataclass(repr=False)
class RuntimeAssembly:
    config: ValidatedDeployment
    trust: TrustedRuntime
    binding: LaunchBinding
    root: object
    audit: FileAudit
    gate: StartupGate
    provider: Provider
    app: object

    def prepare(self):
        check_outbound_environment()
        self.root.check()
        self.config.files.recheck()
        # prepare may initialize the reviewed local platform integration; it must
        # neither consume launch nor acquire a request-owned Session.
        self.trust.prepare(self.binding)
        check(self.current(), "launch-refused", 4)
        self.clock()

    def current(self) -> bool:
        check_outbound_environment()
        self.config.files.recheck()
        current = bounded(self.trust.custody_current) is True
        check_outbound_environment()
        return current

    def clock(self):
        check_outbound_environment()
        now, error = bounded(self.trust.clock)
        check_outbound_environment()
        check(isinstance(now, datetime) and now.tzinfo is not None
              and now.utcoffset() == timedelta(0) and type(error) in (float, int)
              and math.isfinite(error) and 0 <= error <= 1, "clock-unqualified", 4)
        # Additional sanity check, not a substitute for OS-clock qualification.
        check(abs((datetime.now(timezone.utc) - now).total_seconds()) <= 1 + error,
              "clock-unqualified", 4)
        check(now - timedelta(seconds=error) >= self.root.start
              and now + timedelta(seconds=error + 60) < self.root.end,
              "operating-window-closed", 4)
        for client in (self.root.obo_client, self.root.witness_client):
            certificate, _ = client.check()
            check(certificate.not_valid_before_utc <= now - timedelta(seconds=error)
                  and now + timedelta(seconds=60 + error) < certificate.not_valid_after_utc,
                  "credential-expired", 4)
        from cryptography import x509

        certificate = x509.load_pem_x509_certificates(self.config.tls_chain)[0]
        check(certificate.not_valid_before_utc <= now - timedelta(seconds=error)
              and now + timedelta(seconds=60 + error) < certificate.not_valid_after_utc,
              "tls-expired", 4)
        return now, error

    def post_claim(self):
        self.config.files.claimed(Path(self.config.envelope.latch))
        check(self.provider.active and not self.provider.quarantined,
              "launch-refused", 4)
        Budget(self.root, self.clock, self.gate).check(reserve=True)

    def continuing(self):
        check(self.provider.active and not self.provider.quarantined,
              "runtime-quarantine", 4)
        Budget(self.root, self.clock, self.gate).check(reserve=True)


def assemble(config: ValidatedDeployment, *, trust: TrustedRuntime,
             release: ReleaseIdentity | None = None) -> RuntimeAssembly:
    """`release` is a non-CLI evidence seam for independently authored tests."""
    check_outbound_environment()
    if release is None:
        release = release_identity(Path(__file__).absolute().parent.parent, files=config.files)
    root = config.root
    check(release.profile["ca_bundle"]["sha256"] == hashlib.sha256(config.ca_bundle).hexdigest(),
          "outbound-trust-mismatch", 3)
    # In the absence of SSL_CERT_FILE/DIR, the explicit HTTPX transport uses
    # certifi. Its trust_env is independent of the client's trust_env=False.
    # Driver 18's system trust still requires independent qualification.
    import certifi

    check(hashlib.sha256(config.files.read(Path(certifi.where()), limit=CA_BUNDLE_LIMIT)).hexdigest()
          == hashlib.sha256(config.ca_bundle).hexdigest(), "outbound-trust-mismatch", 3)
    pins = {k: v for k, v in root.manifest.items() if k in (
        "signing_key_version_ref", "signing_key_uri", "signing_public_key_sha256",
        "approval_keys", "human_signing_keys", "obo_client_id", "obo_certificate_sha256",
        "witness_client_id", "witness_certificate_sha256", "retained_build",
        "custody_approval_ref", "retention_approval_ref",
    )}
    protected = {
        "inputs": {str(p): list(v) for p, v in config.files.inputs.items()},
        "directories": {str(p): list(v) for p, v in config.files.directories.items()},
        "state": {str(p): list(v) if v else None for p, v in config.files.state.items()},
    }
    binding = LaunchBinding(
        release, config.envelope_hash, root.manifest_hash, root.epoch, config.mode,
        root.retained_genesis_checkpoint_hash, canonical(pins),
        config.envelope.tls.certificate_der_sha256, hashlib.sha256(config.ca_bundle).hexdigest(),
        canonical(protected), os.getpid(), uuid4(),
    )
    audit = FileAudit(Path(config.envelope.audit))
    # Closures are bound to this exact assembly, not selectable config callbacks.
    runtime = None

    def authorize():
        check(runtime.current(), "launch-refused", 4)
        runtime.clock()
        return bounded(trust.authorize_launch) is True

    gate = StartupGate(Path(config.envelope.latch), authorize,
                       lambda: runtime.current(), trust.retain_genesis)
    provider = Provider(root=root, clock=lambda: runtime.clock(), startup_gate=gate,
                        audit=audit, mode=config.mode)
    runtime = RuntimeAssembly(config, trust, binding, root, audit, gate, provider,
                              create_app(enabled=True, provider=provider))
    return runtime
