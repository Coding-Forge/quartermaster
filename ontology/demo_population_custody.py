"""Protected local custody, not an authority provider or a ledger initializer.

Ledger encoding: canonical JSONL. Line zero is immutable genesis; each following
line has sequence, previous_sha256, kind, data. The hash is over the previous
line without LF. No ledger creation/recovery/reset operation is provided.
"""

import fcntl
import os
from pathlib import Path
import stat

from adapters.sql_profile import GovernmentDatabaseProfile
from demo_population import (
    ROOT, DemoError, canonical, decode, digest, exact, hash_value, now, require,
    sha, utc, uuid,
)

LEDGER_LIMIT = 8 * 1024 * 1024
EVIDENCE_LIMIT = 2 * 1024 * 1024
PRIVATE_ROOTS = (ROOT / "ontology/.local",) + (
    (ROOT.parent,) if ROOT.parent.name == ".local" and ROOT.parent.parent.name == "ontology"
    else ())
SHARED = (
    "permit_id run_id mode stage config_sha256 expected_operator_oid operator_reference "
    "target_evidence_sha256 expected_schema_sha256 ledger_id ledger_genesis_sha256 "
    "manifest_sha256 not_before_utc expires_utc max_attempts approval_reference"
)
WRITE = (
    "migration_sha256 payload_sha256 expected_before_projection_sha256 "
    "expected_after_projection_sha256 prior_verification_evidence_sha256 import_id"
)
READ = "expected_observed_projection_sha256"
WRITING = ("migrate", "definitions", "instances", "recover-migration")
RECOVERY_WRITE = (
    "failed_run_id failed_evidence_sha256 diagnosis_sha256 reconciliation_sha256 "
    "expected_ledger_tip_sha256"
)


def permit_fields(mode):
    return SHARED + " " + (WRITE if mode in WRITING else READ) + (
        " " + RECOVERY_WRITE if mode == "recover-migration" else "")


def private_path(path):
    require(type(path) is str and os.path.isabs(path) and os.path.normpath(path) == path,
            "custody-invalid")
    candidate = Path(path)
    require(any(candidate.is_relative_to(root) for root in PRIVATE_ROOTS),
            "custody-invalid")
    return candidate


def secure_open(path, *, directory=False, writable=False):
    candidate = private_path(path)
    descriptors = []
    try:
        descriptors.append(os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
        for part in candidate.parts[1:-1]:
            descriptors.append(os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                       dir_fd=descriptors[-1]))
        fd = os.open(candidate.name, (os.O_RDWR if writable else os.O_RDONLY)
                     | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
                     | (os.O_DIRECTORY if directory else 0), dir_fd=descriptors[-1])
        info = os.fstat(fd)
        try:
            require(info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600)
                    and (stat.S_ISDIR(info.st_mode) if directory else
                         stat.S_ISREG(info.st_mode) and info.st_nlink == 1),
                    "custody-invalid")
        except BaseException:
            os.close(fd)
            raise
        return fd
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def read_private(path, limit=131072):
    fd = secure_open(path)
    try:
        before = os.fstat(fd)
        require(0 < before.st_size <= limit, "custody-invalid")
        result = bytearray()
        while len(result) <= limit:
            chunk = os.read(fd, min(65536, limit + 1 - len(result)))
            if not chunk:
                break
            result.extend(chunk)
        after = os.fstat(fd)
        require(len(result) == before.st_size and
                (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "custody-invalid")
        return bytes(result)
    finally:
        os.close(fd)


def load_inputs(config_path, permit_path, mode, bundle):
    raw_config = read_private(config_path, 16384)
    config = exact(decode(raw_config), (
        "profile expected_tenant_id expected_subscription_id expected_operator_oid "
        "expected_sql_principal target_evidence_path target_evidence_sha256 "
        "ledger_path ledger_id ledger_genesis_sha256"), "config-invalid")
    profile = exact(config["profile"],
                    "host database authority scope encrypt trust_server_certificate "
                    "hostname_validation", "config-invalid")
    require(all(type(profile[k]) is str for k in ("host", "database", "authority", "scope"))
            and all(type(profile[k]) is bool for k in
                    ("encrypt", "trust_server_certificate", "hostname_validation")),
            "config-invalid")
    admitted = GovernmentDatabaseProfile(**profile)
    admitted.validate(frozenset({(admitted.host, admitted.database)}))
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_id"):
        uuid(config[key])
    require(type(config["expected_sql_principal"]) is str
            and 1 <= len(config["expected_sql_principal"]) <= 128, "config-invalid")
    for key in ("target_evidence_sha256", "ledger_genesis_sha256"):
        hash_value(config[key], "config-invalid")
    target_raw = read_private(config["target_evidence_path"])
    require(sha(target_raw) == config["target_evidence_sha256"], "config-invalid")
    target = exact(decode(target_raw), (
        "format profile display_database workspace_name physical_mapping_verified "
        "expected_tenant_id expected_subscription_id expected_operator_oid "
        "ledger_path ledger_id ledger_genesis_sha256 base_schema_sha256 "
        "database_collation schema_change_window approval_reference"), "config-invalid")
    require(target["format"] == "i2-draft-demo-target-v1"
            and target["profile"] == profile
            and target["display_database"] == "ontology_catalog"
            and target["workspace_name"] == "ontology"
            and target["physical_mapping_verified"] is True, "target-mismatch")
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_path", "ledger_id", "ledger_genesis_sha256"):
        require(config[key] == target[key], "config-invalid")
    require(target["base_schema_sha256"] ==
            bundle["manifests"]["migration"]["base_schema_sha256"], "schema-mismatch")
    window = exact(target["schema_change_window"],
                   "not_before_utc expires_utc reference", "approval-denied")
    utc(window["not_before_utc"])
    utc(window["expires_utc"])
    require(type(window["reference"]) is str and 1 <= len(window["reference"]) <= 128,
            "approval-denied")
    require(type(target["database_collation"]) is str and
            1 <= len(target["database_collation"]) <= 128, "config-invalid")
    permit = decode(read_private(permit_path, 16384))
    writing = mode in WRITING
    exact(permit, permit_fields(mode), "approval-denied")
    for key in ("permit_id", "run_id", "expected_operator_oid", "ledger_id"):
        uuid(permit[key])
    for key, value in permit.items():
        if key.endswith("sha256") and value is not None:
            hash_value(value)
    for key in ("operator_reference", "approval_reference"):
        require(type(permit[key]) is str and 1 <= len(permit[key]) <= 128
                and all(ord(c) >= 32 for c in permit[key]), "approval-denied")
    require(permit["mode"] == mode and permit["stage"] == bundle["manifest"]["stage"]
            and type(permit["max_attempts"]) is int and permit["max_attempts"] == 1
            and permit["config_sha256"] == sha(raw_config)
            and permit["manifest_sha256"] == sha(bundle["raw"][permit["stage"]]),
            "approval-denied")
    for key in ("expected_operator_oid", "target_evidence_sha256", "ledger_id",
                "ledger_genesis_sha256"):
        require(permit[key] == config[key], "approval-denied")
    if writing:
        require(permit["migration_sha256"] ==
                bundle["manifests"]["migration"]["sql_sha256"], "approval-denied")
        if mode in ("migrate", "recover-migration"):
            require(permit["import_id"] is None
                    and permit["prior_verification_evidence_sha256"] is None,
                    "approval-denied")
            if mode == "recover-migration":
                from demo_population_recovery import check_recovery_binding
                check_recovery_binding(permit, bundle)
        else:
            uuid(permit["import_id"])
            hash_value(permit["prior_verification_evidence_sha256"])
            require(permit["payload_sha256"] == bundle["manifest"]["payload_sha256"],
                    "approval-denied")
    check_window(permit, target, remaining=180)
    private_path(config["ledger_path"])
    parent = secure_open(str(Path(config["ledger_path"]).parent), directory=True)
    os.close(parent)
    return config, permit, target, admitted


def check_window(permit, target, *, remaining=0):
    current = utc(now())
    from datetime import timedelta
    from demo_population_registry import MANIFEST_SHA256

    anchor = target["schema_change_window"]
    require(utc(anchor["not_before_utc"]) < utc(anchor["expires_utc"]), "approval-denied")
    stage = permit.get("stage")
    scoped_modes = {
        "migration-recovery": ("inspect", "recover-migration", "verify"),
        "definitions": ("inspect", "definitions", "verify"),
        "instances": ("inspect", "instances", "verify"),
    }
    # Only the closed §19.7 continuation uses current permits rather than
    # intersecting with the unchanged anchor's historical execution window.
    scoped = (
        permit.get("config_sha256") ==
        "6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b"
        and permit.get("target_evidence_sha256") ==
        "1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09"
        and permit.get("mode") in scoped_modes.get(stage, ())
        and permit.get("manifest_sha256") == MANIFEST_SHA256[stage]
    )
    if scoped:
        require(timedelta(0) < utc(permit["expires_utc"]) - utc(permit["not_before_utc"])
                <= timedelta(minutes=30), "approval-denied")
    for window in ((permit,) if scoped else (permit, anchor)):
        require(utc(window["not_before_utc"]) <= current
                and current + timedelta(seconds=remaining) <= utc(window["expires_utc"]),
                "approval-denied")


def write_all(fd, raw):
    position = 0
    while position < len(raw):
        written = os.write(fd, raw[position:position + 65536])
        require(written > 0, "custody-invalid")
        position += written
    os.fsync(fd)


class Ledger:
    """Whole-invocation flock, append-only reservation and conservative latch."""

    def __init__(self, config, custody_directory, *, bundle=None):
        self.config = config
        self.custody = private_path(custody_directory)
        self.fd = self.directory = -1
        self.records = []
        self.size = 0
        self.previous = None
        self.bundle = bundle

    def __enter__(self):
        try:
            self.directory = secure_open(str(self.custody), directory=True)
            os.fsync(self.directory)
            self.fd = secure_open(self.config["ledger_path"], writable=True)
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise DemoError("attempt-consumed") from None
            info = os.fstat(self.fd)
            require(0 < info.st_size <= LEDGER_LIMIT, "custody-invalid")
            raw = os.read(self.fd, LEDGER_LIMIT + 1)
            require(len(raw) == info.st_size and raw.endswith(b"\n"), "custody-invalid")
            lines = raw[:-1].split(b"\n")
            genesis = exact(decode(lines[0]),
                            "format ledger_id profile_sha256", "custody-invalid")
            require(genesis == {
                "format": "i2-draft-demo-ledger-v1", "ledger_id": self.config["ledger_id"],
                "profile_sha256": digest(self.config["profile"]),
            } and canonical(genesis) == lines[0]
                and sha(lines[0]) == self.config["ledger_genesis_sha256"], "custody-invalid")
            self.previous = sha(lines[0])
            self.size = len(raw)
            for sequence, line in enumerate(lines[1:], 1):
                record = exact(decode(line), "sequence previous_sha256 kind data",
                               "custody-invalid")
                require(type(record["sequence"]) is int and record["sequence"] == sequence
                        and record["previous_sha256"] == self.previous
                        and record["kind"] in ("reserve", "intent", "complete", "outcome",
                                               "recovery-completion",
                                               "pre-dispatch-disposition")
                        and type(record["data"]) is dict and canonical(record) == line,
                        "custody-invalid")
                self.previous = sha(line)
                self.records.append(record)
            self._states()  # Reject corrupt transitions even for read-only runs.
            return self
        except BaseException as exc:
            self.close()
            if isinstance(exc, DemoError) and exc.code == "attempt-consumed":
                raise
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            raise DemoError("custody-invalid") from None

    def close(self):
        error = None
        for name in ("fd", "directory"):
            descriptor = getattr(self, name)
            if descriptor >= 0:
                try:
                    os.close(descriptor)
                except OSError:
                    error = DemoError("cleanup-failed")
                setattr(self, name, -1)
        if error:
            raise error

    def __exit__(self, *exc):
        self.close()

    def _states(self):
        runs, permits = {}, set()
        for record in self.records:
            data, kind = record["data"], record["kind"]
            if kind == "recovery-completion":
                from demo_population_recovery import validate_completion
                validate_completion(self, runs, data)
                continue
            if kind == "pre-dispatch-disposition":
                from demo_population_disposition import validate_disposition
                validate_disposition(self, runs, data, record["previous_sha256"])
                continue
            if kind == "reserve":
                exact(data, "permit evidence_path reserved_at_utc", "custody-invalid")
                permit = data["permit"]
                require(type(permit) is dict, "custody-invalid")
                exact(permit, permit_fields(permit.get("mode")), "custody-invalid")
                run, pid = uuid(permit["run_id"]), uuid(permit["permit_id"])
                require(run not in runs and pid not in permits, "custody-invalid")
                require(permit["ledger_id"] == self.config["ledger_id"]
                        and permit["ledger_genesis_sha256"] ==
                        self.config["ledger_genesis_sha256"]
                        and permit["target_evidence_sha256"] ==
                        self.config["target_evidence_sha256"], "custody-invalid")
                private_path(data["evidence_path"])
                utc(data["reserved_at_utc"])
                permits.add(pid)
                runs[run] = {"reservation": data, "pending": None, "events": [],
                             "outcome": None, "dispatched": False, "resolved": False,
                             "composite_verification": False}
                continue
            require(type(data.get("run_id")) is str and data["run_id"] in runs,
                    "custody-invalid")
            state = runs[data["run_id"]]
            require(state["outcome"] is None, "custody-invalid")
            if kind in ("intent", "complete"):
                exact(data, "run_id operation at_utc", "custody-invalid")
                utc(data["at_utc"])
                require(type(data["operation"]) is str and
                        1 <= len(data["operation"]) <= 64, "custody-invalid")
                if kind == "intent":
                    require(state["pending"] is None, "custody-invalid")
                    state["pending"] = data["operation"]
                    state["dispatched"] = True
                else:
                    require(state["pending"] == data["operation"], "custody-invalid")
                    state["pending"] = None
                state["events"].append(record)
            else:
                exact(data, "run_id code outcome evidence_path evidence_sha256",
                      "custody-invalid")
                require(data["evidence_path"] == state["reservation"]["evidence_path"],
                        "custody-invalid")
                hash_value(data["evidence_sha256"], "custody-invalid")
                require(data["outcome"] in (
                    "inspected", "not-applied", "rolled-back", "partial-applied",
                    "committed-unverified", "verified", "unknown"), "custody-invalid")
                state["outcome"] = data
        return runs, permits

    def append(self, kind, data):
        record = {"sequence": len(self.records) + 1, "previous_sha256": self.previous,
                  "kind": kind, "data": data}
        raw = canonical(record)
        require(self.size + len(raw) + 1 <= LEDGER_LIMIT, "custody-invalid")
        # Also refuse replacement/unlink of the opened ledger during this run.
        check = secure_open(self.config["ledger_path"])
        try:
            require(os.fstat(check).st_ino == os.fstat(self.fd).st_ino
                    and os.fstat(check).st_dev == os.fstat(self.fd).st_dev,
                    "custody-invalid")
        finally:
            os.close(check)
        os.lseek(self.fd, 0, os.SEEK_END)
        write_all(self.fd, raw + b"\n")
        self.size += len(raw) + 1
        self.previous = sha(raw)
        self.records.append(record)

    def reserve(self, permit):
        runs, permits = self._states()
        require(permit["run_id"] not in runs and permit["permit_id"] not in permits,
                "attempt-consumed")
        if permit.get("import_id") is not None:
            require(not any(state["reservation"]["permit"].get("import_id") ==
                            permit["import_id"] for state in runs.values()), "attempt-consumed")
        recovery = permit["mode"] == "recover-migration"
        if recovery:
            from demo_population_recovery import validate_history
            validate_history(self, runs)
            require(permit["expected_ledger_tip_sha256"] == self.previous, "approval-denied")
            require(not any(s["reservation"]["permit"]["mode"] == "recover-migration"
                            and s["dispatched"] for s in runs.values()), "target-latched")
        if permit["mode"] in WRITING:
            for state in runs.values():
                old = state["reservation"]["permit"]
                if old["mode"] not in WRITING or state["resolved"]:
                    continue
                if recovery and old["run_id"] == permit["failed_run_id"]:
                    continue
                result = state["outcome"]
                require(not state["pending"] and not (
                    state["dispatched"] and (result is None or
                    result["outcome"] not in ("verified", "rolled-back")))
                    and not (result is not None and result["outcome"] == "unknown"),
                    "target-latched")
            if any(state.get("pre_dispatch_disposition") for state in runs.values()):
                from demo_population_disposition import require_native_probe
                require_native_probe(self)
        # Leave space for one bounded run; exhaustion cannot strand a new intent.
        require(self.size + 262144 <= LEDGER_LIMIT, "custody-invalid")
        name = permit["run_id"] + ".json"
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=self.directory)
        os.fsync(fd)
        os.close(fd)
        os.fsync(self.directory)
        evidence_path = str(self.custody / name)
        self.append("reserve", {"permit": permit, "evidence_path": evidence_path,
                                "reserved_at_utc": now()})
        return evidence_path

    def capture(self, path, evidence):
        raw = canonical(evidence)
        require(len(raw) <= EVIDENCE_LIMIT, "evidence-failed")
        fd = secure_open(path, writable=True)
        try:
            require(os.fstat(fd).st_size == 0, "evidence-failed")
            write_all(fd, raw)
        finally:
            os.close(fd)
        os.fsync(self.directory)
        return sha(raw)

    def checkpoint(self, permit, evidence):
        """One immutable durable before-capture, never an executable reference."""
        name = permit["run_id"] + ".before.json"
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=self.directory)
        try:
            raw = canonical(evidence)
            require(len(raw) <= EVIDENCE_LIMIT, "evidence-failed")
            write_all(fd, raw)
        finally:
            os.close(fd)
        os.fsync(self.directory)
        return {"path": str(self.custody / name), "sha256": sha(raw)}

    def evidence(self, state, *, confirmed_write=False):
        result = state["outcome"]
        require(result is not None and state["pending"] is None and (
            result["outcome"] == "verified" and result["code"] is None or
            confirmed_write and result["outcome"] == "committed-unverified"),
                "readback-mismatch")
        raw = read_private(result["evidence_path"], EVIDENCE_LIMIT)
        require(sha(raw) == result["evidence_sha256"], "readback-mismatch")
        evidence = decode(raw, EVIDENCE_LIMIT)
        require(evidence["permit"] == state["reservation"]["permit"]
                and evidence["config"]["profile"] == self.config["profile"]
                and evidence["config"]["ledger_id"] == self.config["ledger_id"],
                "readback-mismatch")
        return evidence

    def completed_write(self, stage):
        runs, _ = self._states()
        if stage == "migration":
            composite = [s for s in runs.values() if s["resolved"]
                         and s["reservation"]["permit"]["mode"] == "recover-migration"]
            if composite:
                require(len(composite) == 1, "readback-mismatch")
                return composite[0], self.evidence(composite[0], confirmed_write=True)
        matching = [state for state in runs.values()
                    if state["reservation"]["permit"]["stage"] == stage
                    and state["reservation"]["permit"]["mode"] in
                    ("migrate", "definitions", "instances")
                    and state["outcome"] is not None
                    and state["outcome"]["outcome"] in ("verified", "committed-unverified")]
        require(len(matching) == 1, "readback-mismatch")
        state = matching[0]
        terminal = "ddl-5" if stage == "migration" else "commit"
        require(any(event["kind"] == "complete" and event["data"]["operation"] == terminal
                    for event in state["events"]), "readback-mismatch")
        # A fresh read may reconcile a fully acknowledged commit whose first
        # readback failed. Its old outcome remains latched; this never clears it.
        return state, self.evidence(state, confirmed_write=True)

    def predecessor(self, permit):
        stages = ("migration", "definitions", "instances")
        prior = stages[stages.index(permit["stage"]) - 1]
        matches = []
        for state in self._states()[0].values():
            old = state["reservation"]["permit"]
            outcome = state["outcome"]
            eligible = old["stage"] == prior or (
                prior == "migration" and state["composite_verification"])
            if old["mode"] == "verify" and eligible and outcome and (
                outcome["evidence_sha256"] == permit["prior_verification_evidence_sha256"]):
                matches.append(state)
        require(len(matches) == 1, "approval-denied")
        return self.evidence(matches[0])
