"""Default-off, isolated current-state Fabric demo consumer (§19.8).

Imports do no I/O. Population/recovery custody is never instantiated or amended.
Private inputs are human trust bindings, not a signed authority or write proof.
"""

import fcntl
import os
import re
import select
import signal
import stat
import struct
import time
from dataclasses import asdict, dataclass, field
from datetime import timedelta
from pathlib import Path

from demo_population import (
    CATALOG,
    EXTENSION,
    MANIFESTS,
    ROLES,
    ROOT,
    SCHEMA,
    TABLES,
    VALIDATOR,
    DemoError,
    canonical,
    decode,
    digest,
    exact,
    hash_value,
    load_bundle,
    now,
    projection,
    sha,
    utc,
    uuid,
    validate_draft,
)

MODE = "i2-demo-current-state-read"
LIMITATIONS = (
    "synthetic-current-state-only", "one-synthetic-group-only",
    "draft-not-publication-or-authority", "not-gold-readiness",
    "no-schedule-impact", "no-source-history",
    "instances-historical-proof-missing", "historical-session-closure-unproven",
    "write-hold-remains",
)
CODES = frozenset((
    "disabled", "request-invalid", "config-invalid", "artifact-mismatch",
    "approval-denied", "baseline-invalid", "custody-invalid", "attempt-consumed",
    "identity-denied", "target-mismatch", "permission-denied", "schema-mismatch",
    "payload-invalid", "bounds-exceeded", "drift-detected", "transaction-unsupported",
    "timeout", "cancelled", "sql-failed", "rollback-unconfirmed", "cleanup-failed",
    "evidence-failed",
))
# Explicit transitive repository helper surface, not a glob or remote discovery.
SOURCE_PATHS = (
    "ontology/demo_read.py",
    "ontology/operator_demo_read.py",
    "ontology/adapters/demo_read_odbc.py",
    "ontology/demo_population.py",
    "ontology/demo_population_registry.py",
    "ontology/demo_population_schema.py",
    "ontology/demo_population_custody.py",
    "ontology/demo_population_recovery.py",
    "ontology/operational_records.py",
    "ontology/operational_example.py",
    "ontology/adapters/demo_population_odbc.py",
    "ontology/adapters/operator_initialization.py",
    "ontology/adapters/operator_initialization_odbc.py",
    "ontology/adapters/operator_initialization_queries.py",
    "ontology/adapters/operator_sql_preflight.py",
    "ontology/adapters/sql_profile.py",
    "ontology/contracts/validate.py",
)
CONFIG_FIELDS = "format population_config baseline evidence_directory"
BASELINE_FIELDS = (
    "format population_config_sha256 target_evidence_sha256 reconciliation "
    "reconciliation_review_reference historical_ledger schema_sha256 projection_sha256 "
    "demo_rows_sha256 historical_write_evidence historical_session_closure write_hold"
)
ADMISSION_FIELDS = (
    "format purpose admission_id run_id config_sha256 baseline_sha256 query_set_sha256 "
    "reader_source_sha256 expected_operator_oid not_before_utc expires_utc max_attempts "
    "approval_reference"
)
POPULATION_FIELDS = (
    "profile expected_tenant_id expected_subscription_id expected_operator_oid "
    "expected_sql_principal target_evidence_path target_evidence_sha256 "
    "ledger_path ledger_id ledger_genesis_sha256"
)
TARGET_FIELDS = (
    "format profile display_database workspace_name physical_mapping_verified "
    "expected_tenant_id expected_subscription_id expected_operator_oid ledger_path ledger_id "
    "ledger_genesis_sha256 base_schema_sha256 database_collation schema_change_window "
    "approval_reference"
)


class ReadError(Exception):
    def __init__(self, code):
        self.code = code if code in CODES else "sql-failed"
        super().__init__(self.code)


def check(condition, code="payload-invalid"):
    if not condition:
        raise ReadError(code)


def failure_code(exc):
    if isinstance(exc, (KeyboardInterrupt, SystemExit)):
        return "cancelled"
    code = getattr(exc, "code", None)
    if code in CODES:
        return code
    if code in ("identity-context-denied", "token-unavailable", "token-expired"):
        return "identity-denied"
    if code in ("permit-expired",):
        return "approval-denied"
    if code in ("readback-mismatch", "result-invalid"):
        return "payload-invalid"
    if isinstance(exc, TimeoutError):
        return "timeout"
    if type(exc).__name__ == "CancelledError":
        return "cancelled"
    return "sql-failed"


@dataclass(frozen=True)
class Dependency:
    supplier_id: str
    part_number: str
    program_id: str
    bom_id: str
    bom_quantity: int
    sole_source: bool
    as_of_date: str


@dataclass(frozen=True, repr=False)
class ValidatedSqlCapture:
    """Detached validated bytes, never fixture- or report-supplied runtime rows."""
    catalog_bytes: bytes
    documents_bytes: bytes
    provenance_bytes: bytes


@dataclass(frozen=True, repr=False)
class DemoReadOutcome:
    outcome: str
    run_id: str | None = None
    code: str | None = None
    dependency: Dependency | None = None
    _provenance_bytes: bytes | None = field(default=None, repr=False)
    evidence_sha256: str | None = None
    mode: str = field(default=MODE, init=False)
    limitations: tuple[str, ...] = field(default=LIMITATIONS, init=False)

    @property
    def provenance(self):
        """A detached private projection; deliberately absent from repr/CLI."""
        return decode(self._provenance_bytes) if self._provenance_bytes is not None else None

    def to_dict(self):
        """Complete private library shape; use public_summary for operator output."""
        return {
            "mode": self.mode, "outcome": self.outcome, "run_id": self.run_id,
            "code": self.code, "dependency": asdict(self.dependency) if self.dependency else None,
            "provenance": self.provenance, "evidence_sha256": self.evidence_sha256,
            "limitations": list(self.limitations),
        }


def _id(value, code="config-invalid"):
    check(type(value) is str and 1 <= len(value) <= 128
          and all(32 <= ord(c) <= 126 for c in value), code)
    return value


def syntactic_paths(config_path, admission_path):
    check(all(type(path) is str and os.path.isabs(path) and
              os.path.normpath(path) == path for path in (config_path, admission_path)),
          "request-invalid")


def check_window(admission, remaining=0):
    start, end, current = (utc(admission["not_before_utc"]),
                           utc(admission["expires_utc"]), utc(now()))
    check(timedelta(0) < end - start <= timedelta(minutes=30)
          and start <= current and current + timedelta(seconds=remaining) < end,
          "approval-denied")


def _protected(path, *, directory=False):
    """Reuse no-symlink opener, and enforce owner-only private ancestors."""
    from demo_population_custody import PRIVATE_ROOTS, private_path, secure_open

    candidate = private_path(path)
    roots = [root for root in PRIVATE_ROOTS if candidate.is_relative_to(root)]
    check(bool(roots), "custody-invalid")
    root = max(roots, key=lambda p: len(p.parts))
    for parent in (root,) + tuple(
            root.joinpath(*candidate.relative_to(root).parts[:i])
            for i in range(1, len(candidate.relative_to(root).parts))):
        fd = secure_open(str(parent), directory=True)
        os.close(fd)
    return secure_open(path, directory=directory)


def _snapshot_fd(fd, limit):
    before = os.fstat(fd)
    check(0 < before.st_size <= limit, "custody-invalid")
    raw = bytearray()
    while len(raw) <= limit:
        chunk = os.read(fd, min(65536, limit + 1 - len(raw)))
        if not chunk:
            break
        raw.extend(chunk)
    after = os.fstat(fd)
    check(_file_identity(before) == _file_identity(after)
          and len(raw) == before.st_size, "custody-invalid")
    return bytes(raw)


def _file_identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_uid, info.st_mode, info.st_nlink)


class _Snapshots:
    def __init__(self):
        self.cache = {}

    def read(self, path, limit):
        if path not in self.cache:
            fd = _protected(path)
            try:
                before = os.fstat(fd)
                check(before.st_size <= limit, "bounds-exceeded")
                raw = _snapshot_fd(fd, limit)
                # Check that the opened file is still the protected path.
                other = _protected(path)
                try:
                    check(_file_identity(os.fstat(other)) == _file_identity(before),
                          "custody-invalid")
                finally:
                    os.close(other)
                self.cache[path] = raw
            finally:
                os.close(fd)
        raw = self.cache[path]
        check(0 < len(raw) <= limit, "bounds-exceeded")
        return raw

    def ref(self, value, limit):
        exact(value, "path sha256", "config-invalid")
        hash_value(value["sha256"], "config-invalid")
        raw = self.read(value["path"], limit)
        check(sha(raw) == value["sha256"], "artifact-mismatch")
        return raw


def reader_source_sha256():
    """Hash only this explicit repository-relative path map."""
    hashes = {}
    for path in SOURCE_PATHS:
        descriptors = []
        try:
            descriptors.append(os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
            for part in path.split("/")[:-1]:
                descriptors.append(os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                           dir_fd=descriptors[-1]))
            descriptors.append(os.open(path.split("/")[-1], os.O_RDONLY | os.O_NOFOLLOW
                                       | os.O_NONBLOCK, dir_fd=descriptors[-1]))
            info = os.fstat(descriptors[-1])
            check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "artifact-mismatch")
            hashes[path] = sha(_snapshot_fd(descriptors[-1], 262144))
        finally:
            for fd in reversed(descriptors):
                os.close(fd)
    return digest(hashes)


def _internal_inventory(rows, code):
    """Validate the complete ordered inventory without repairing its contents."""
    check(type(rows) is list and len(rows) <= 512, code)
    seen, previous = set(), None
    for row in rows:
        exact(row, "object_id parent_id internal_type", code)
        for name, lower, upper in (("object_id", 1, 2147483647),
                                   ("parent_id", 0, 2147483647),
                                   ("internal_type", 0, 255)):
            check(type(row[name]) is int and lower <= row[name] <= upper, code)
        key = (row["parent_id"], row["internal_type"], row["object_id"])
        check(row["object_id"] not in seen and (previous is None or previous < key), code)
        seen.add(row["object_id"])
        previous = key
    return rows


def _expected_internal_inventory(snapshots, baseline, population, target):
    """Extract only the accepted report's fixed Q12b expectation, preidentity."""
    from adapters.demo_read_odbc import METADATA
    from adapters.operator_initialization_queries import QUERIES

    try:
        reference = exact(baseline["reconciliation"], "path sha256", "baseline-invalid")
        hash_value(reference["sha256"], "baseline-invalid")
        check(baseline["reconciliation_review_reference"] ==
              "accepted-reconciliation-sha256:" + reference["sha256"], "baseline-invalid")
        try:
            raw = snapshots.ref(reference, 2 * 1024 * 1024)
        except OSError:
            raise ReadError("baseline-invalid") from None
        report = exact(decode(raw, 2 * 1024 * 1024),
                       "format started_at_utc completed_at_utc identity_checked_at_utc "
                       "config target permit manifests observations sessions outcome code "
                       "acknowledged_ddl", "baseline-invalid")
        check(report["format"] == "i2-draft-demo-evidence-v1"
              and report["outcome"] == "not-applied"
              and report["code"] == "readback-mismatch"
              and type(report["acknowledged_ddl"]) is int
              and report["acknowledged_ddl"] == 0, "baseline-invalid")
        start, end = utc(report["started_at_utc"]), utc(report["completed_at_utc"])
        check(start <= utc(report["identity_checked_at_utc"]) <= end, "baseline-invalid")
        check(type(report["config"]) is dict and type(report["target"]) is dict
              and canonical(report["config"]) == canonical(population)
              and canonical(report["target"]) == canonical(target), "baseline-invalid")
        permit = report["permit"]
        check(type(permit) is dict and type(report["manifests"]) is dict, "baseline-invalid")
        expected_permit = {
            "mode": "verify", "stage": "instances",
            "config_sha256": baseline["population_config_sha256"],
            "target_evidence_sha256": baseline["target_evidence_sha256"],
            "expected_schema_sha256": baseline["schema_sha256"],
            "expected_observed_projection_sha256": baseline["projection_sha256"],
            **{key: population[key] for key in
               ("expected_operator_oid", "ledger_id", "ledger_genesis_sha256")},
        }
        check(all(key in permit and canonical(permit[key]) == canonical(value)
                  for key, value in expected_permit.items()), "baseline-invalid")
        observations = report["observations"]
        check(type(observations) is list and len(observations) == 1, "baseline-invalid")
        observation = exact(observations[0], "identity metadata observed_at_utc schema tables",
                            "baseline-invalid")
        metadata = exact(observation["metadata"], " ".join(METADATA), "baseline-invalid")
        check(all(type(rows) is list for rows in metadata.values())
              and type(observation["schema"]) is list
              and type(observation["tables"]) is dict, "baseline-invalid")
        identity = exact(observation["identity"],
                         "database_name principal_name view_definition database_collation "
                         "schema_owner create_table alter_schema", "baseline-invalid")
        check(identity["database_name"] == population["profile"]["database"]
              and identity["principal_name"] == population["expected_sql_principal"]
              and identity["database_collation"] == target["database_collation"]
              and identity["schema_owner"] == "dbo"
              and type(identity["view_definition"]) is int
              and identity["view_definition"] == 1, "baseline-invalid")
        check(all(type(identity[key]) is int and identity[key] in (0, 1)
                  for key in ("create_table", "alter_schema")), "baseline-invalid")
        check(start <= utc(observation["observed_at_utc"]) <= end
              and digest(observation["schema"]) == baseline["schema_sha256"],
              "baseline-invalid")
        rows = _internal_inventory(metadata["Q12b"], "baseline-invalid")
        query = QUERIES["Q12b"]
        check(query.columns == (("object_id", 4), ("parent_id", 4), ("internal_type", -6)),
              "baseline-invalid")
        sessions = report["sessions"]
        check(type(sessions) is list and len(sessions) == 1
              and type(sessions[0]) is list
              and all(type(entry) is dict for entry in sessions[0]), "baseline-invalid")
        query_hash = sha(query.sql.encode("utf-8"))
        traces = [entry for entry in sessions[0]
                  if entry.get("kind") == "query" and entry.get("sql_sha256") == query_hash]
        check(len(traces) == 1, "baseline-invalid")
        trace = exact(traces[0],
                      "kind sql_sha256 columns rows started_at_utc completed_at_utc",
                      "baseline-invalid")
        check(trace["columns"] == ["object_id", "parent_id", "internal_type"]
              and canonical(trace["rows"]) == canonical(rows)
              and start <= utc(trace["started_at_utc"])
              <= utc(trace["completed_at_utc"]) <= end, "baseline-invalid")
        return rows
    except DemoError as exc:
        raise ReadError(exc.code if exc.code in
                        ("artifact-mismatch", "custody-invalid", "bounds-exceeded")
                        else "baseline-invalid") from None
    except (AttributeError, LookupError, TypeError, ValueError):
        raise ReadError("baseline-invalid") from None


def _load_inputs(config_path, admission_path):
    from adapters.demo_read_odbc import query_set_sha256
    from adapters.sql_profile import GovernmentDatabaseProfile

    snapshots = _Snapshots()
    raw_config = snapshots.read(config_path, 16384)
    config = exact(decode(raw_config), CONFIG_FIELDS, "config-invalid")
    check(config["format"] == "i2-demo-read-config-v1", "config-invalid")
    raw_baseline = snapshots.ref(config["baseline"], 32768)
    baseline = exact(decode(raw_baseline), BASELINE_FIELDS, "baseline-invalid")
    check(baseline["format"] == "i2-demo-current-state-baseline-v1"
          and baseline["historical_write_evidence"] == "instances-proof-missing-terminal-absent"
          and baseline["historical_session_closure"] == "unproven"
          and baseline["write_hold"] is True, "baseline-invalid")
    for key in ("population_config_sha256", "target_evidence_sha256", "schema_sha256",
                "projection_sha256", "demo_rows_sha256"):
        hash_value(baseline[key], "baseline-invalid")
    raw_population = snapshots.ref(config["population_config"], 16384)
    population = exact(decode(raw_population), POPULATION_FIELDS, "config-invalid")
    check(sha(raw_population) == baseline["population_config_sha256"], "baseline-invalid")
    profile = exact(population["profile"],
                    "host database authority scope encrypt trust_server_certificate "
                    "hostname_validation", "config-invalid")
    check(all(type(profile[k]) is str for k in ("host", "database", "authority", "scope"))
          and all(type(profile[k]) is bool for k in
                  ("encrypt", "trust_server_certificate", "hostname_validation")),
          "config-invalid")
    admitted = GovernmentDatabaseProfile(**profile)
    admitted.validate(frozenset({(admitted.host, admitted.database)}))
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_id"):
        uuid(population[key])
    _id(population["expected_sql_principal"])
    for key in ("target_evidence_sha256", "ledger_genesis_sha256"):
        hash_value(population[key], "config-invalid")
    raw_target = snapshots.read(population["target_evidence_path"], 131072)
    check(sha(raw_target) == population["target_evidence_sha256"] ==
          baseline["target_evidence_sha256"], "artifact-mismatch")
    target = exact(decode(raw_target), TARGET_FIELDS, "config-invalid")
    check(target["format"] == "i2-draft-demo-target-v1"
          and target["profile"] == profile
          and target["display_database"] == "ontology_catalog"
          and target["workspace_name"] == "ontology"
          and target["physical_mapping_verified"] is True, "target-mismatch")
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_path", "ledger_id", "ledger_genesis_sha256"):
        check(target[key] == population[key], "target-mismatch")
    _id(target["database_collation"])
    _id(target["approval_reference"])
    window = exact(target["schema_change_window"], "not_before_utc expires_utc reference",
                   "config-invalid")
    check(utc(window["not_before_utc"]) < utc(window["expires_utc"]), "config-invalid")
    _id(window["reference"])
    expected_internal_inventory = _expected_internal_inventory(
        snapshots, baseline, population, target)
    ledger = exact(baseline["historical_ledger"],
                   "path ledger_id genesis_sha256 size_bytes file_sha256", "baseline-invalid")
    check(type(ledger["size_bytes"]) is int and 1 <= ledger["size_bytes"] <= 8 * 1024 * 1024,
          "baseline-invalid")
    hash_value(ledger["file_sha256"], "baseline-invalid")
    for baseline_key, population_key in (("path", "ledger_path"), ("ledger_id", "ledger_id"),
                                         ("genesis_sha256", "ledger_genesis_sha256")):
        check(ledger[baseline_key] == population[population_key], "baseline-invalid")
    raw_admission = snapshots.read(admission_path, 16384)
    admission = exact(decode(raw_admission), ADMISSION_FIELDS, "approval-denied")
    check(admission["format"] == "i2-demo-read-admission-v1"
          and admission["purpose"] == "current-state-demo-read-only"
          and type(admission["max_attempts"]) is int and admission["max_attempts"] == 1,
          "approval-denied")
    for key in ("admission_id", "run_id", "expected_operator_oid"):
        uuid(admission[key])
    for key in ("config_sha256", "baseline_sha256", "query_set_sha256", "reader_source_sha256"):
        hash_value(admission[key])
    _id(admission["approval_reference"], "approval-denied")
    check(admission["config_sha256"] == sha(raw_config)
          and admission["baseline_sha256"] == sha(raw_baseline)
          and admission["expected_operator_oid"] == population["expected_operator_oid"],
          "approval-denied")
    check_window(admission, 180)
    check(admission["query_set_sha256"] == query_set_sha256()
          and admission["reader_source_sha256"] == reader_source_sha256(), "artifact-mismatch")
    # Artifacts supply validation expectations only, never acquisition or results.
    bundle = load_bundle(str(ROOT / MANIFESTS["instances"]))
    from demo_population_recovery import load_recovery_bundle
    bundle = load_recovery_bundle(bundle)
    check(target["base_schema_sha256"] ==
          bundle["manifests"]["migration"]["base_schema_sha256"], "schema-mismatch")
    check(baseline["schema_sha256"] ==
          digest(bundle["manifests"]["migration"]["after_inventory"]), "baseline-invalid")
    return {
        "config": config, "baseline": baseline, "population": population,
        "target": target, "admission": admission, "bundle": bundle,
        "expected_internal_inventory": expected_internal_inventory,
        "input_hashes": {path: sha(raw) for path, raw in snapshots.cache.items()},
    }


class _ReadCustody:
    """Read-only original inode lock; exclusively created new read evidence."""
    def __init__(self, inputs):
        self.inputs = inputs
        self.ledger_fd = self.directory_fd = -1
        self.reserved = False
        self.ledger_info = None

    def open(self):
        baseline = self.inputs["baseline"]
        binding = baseline["historical_ledger"]
        self.ledger_fd = _protected(binding["path"])
        fcntl.flock(self.ledger_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.ledger_info = os.fstat(self.ledger_fd)
        raw = _snapshot_fd(self.ledger_fd, 8 * 1024 * 1024)
        check(len(raw) == binding["size_bytes"] and sha(raw) == binding["file_sha256"],
              "custody-invalid")
        check(raw.endswith(b"\n"), "custody-invalid")
        lines = raw[:-1].split(b"\n")
        genesis = decode(lines[0])
        check(genesis == {
            "format": "i2-draft-demo-ledger-v1", "ledger_id": binding["ledger_id"],
            "profile_sha256": digest(self.inputs["population"]["profile"]),
        } and canonical(genesis) == lines[0]
            and sha(lines[0]) == binding["genesis_sha256"], "custody-invalid")
        previous = sha(lines[0])
        for sequence, line in enumerate(lines[1:], 1):
            entry = exact(decode(line), "sequence previous_sha256 kind data", "custody-invalid")
            check(type(entry["sequence"]) is int and entry["sequence"] == sequence
                  and entry["previous_sha256"] == previous and canonical(entry) == line
                  and entry["kind"] in ("reserve", "intent", "complete", "outcome",
                                        "recovery-completion", "pre-dispatch-disposition")
                  and type(entry["data"]) is dict, "custody-invalid")
            previous = sha(line)
        self.directory_fd = _protected(self.inputs["config"]["evidence_directory"], directory=True)
        return self

    def recheck(self):
        binding = self.inputs["baseline"]["historical_ledger"]
        other = _protected(binding["path"])
        try:
            check(_file_identity(os.fstat(other)) == _file_identity(self.ledger_info) ==
                  _file_identity(os.fstat(self.ledger_fd)), "custody-invalid")
        finally:
            os.close(other)
        os.lseek(self.ledger_fd, 0, os.SEEK_SET)
        check(sha(_snapshot_fd(self.ledger_fd, 8 * 1024 * 1024)) == binding["file_sha256"],
              "custody-invalid")
        directory = _protected(self.inputs["config"]["evidence_directory"], directory=True)
        try:
            check((os.fstat(directory).st_dev, os.fstat(directory).st_ino) ==
                  (os.fstat(self.directory_fd).st_dev, os.fstat(self.directory_fd).st_ino),
                  "custody-invalid")
        finally:
            os.close(directory)

    def _create(self, name, raw):
        from demo_population_custody import write_all
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                     | os.O_CLOEXEC, 0o600, dir_fd=self.directory_fd)
        try:
            os.fchmod(fd, 0o600)
            write_all(fd, raw)
        finally:
            os.close(fd)
        os.fsync(self.directory_fd)

    def reserve(self):
        admission = self.inputs["admission"]
        names, size, runs, admissions = [], 0, set(), set()
        with os.scandir(self.directory_fd) as entries:
            for entry in entries:
                check(len(names) < 1024, "bounds-exceeded")
                check(re.fullmatch(
                    r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
                    r"(?:\.attempt|\.evidence\.json)", entry.name) is not None,
                    "custody-invalid")
                names.append(entry.name)
        evidence_ids = set()
        check(admission["admission_id"] + ".attempt" not in names
              and admission["admission_id"] + ".evidence.json" not in names,
              "attempt-consumed")
        for name in names:
            if name.endswith(".evidence.json"):
                evidence_ids.add(name.removesuffix(".evidence.json"))
                fd = _protected(str(Path(self.inputs["config"]["evidence_directory"]) / name))
                try:
                    check(os.fstat(fd).st_size <= 2 * 1024 * 1024, "bounds-exceeded")
                finally:
                    os.close(fd)
                continue
            fd = _protected(str(Path(self.inputs["config"]["evidence_directory"]) / name))
            try:
                raw = _snapshot_fd(fd, 4096)
            finally:
                os.close(fd)
            size += len(raw)
            check(size <= 1024 * 1024, "bounds-exceeded")
            header = exact(decode(raw),
                           "format run_id admission_id config_sha256 baseline_sha256 started_at_utc",
                           "custody-invalid")
            check(header["format"] == "i2-demo-read-attempt-v1" and canonical(header) == raw,
                  "custody-invalid")
            uuid(header["run_id"])
            uuid(header["admission_id"])
            hash_value(header["config_sha256"], "custody-invalid")
            hash_value(header["baseline_sha256"], "custody-invalid")
            utc(header["started_at_utc"])
            check(name == header["admission_id"] + ".attempt"
                  and header["run_id"] not in runs and header["admission_id"] not in admissions,
                  "custody-invalid")
            runs.add(header["run_id"])
            admissions.add(header["admission_id"])
        check(evidence_ids <= admissions, "custody-invalid")
        check(admission["run_id"] not in runs and admission["admission_id"] not in admissions,
              "attempt-consumed")
        check(len(names) <= 1022, "bounds-exceeded")
        check_window(admission, 180)
        self.recheck()
        header = {
            "format": "i2-demo-read-attempt-v1", "run_id": admission["run_id"],
            "admission_id": admission["admission_id"],
            "config_sha256": admission["config_sha256"],
            "baseline_sha256": admission["baseline_sha256"], "started_at_utc": now(),
        }
        try:
            self._create(admission["admission_id"] + ".attempt", canonical(header))
        except FileExistsError:
            raise ReadError("attempt-consumed") from None
        self.reserved = True

    def evidence(self, value):
        raw = canonical(value)
        check(len(raw) <= 2 * 1024 * 1024, "evidence-failed")
        self._create(self.inputs["admission"]["admission_id"] + ".evidence.json", raw)
        return sha(raw)

    def close(self):
        failed = False
        for attr in ("directory_fd", "ledger_fd"):
            fd = getattr(self, attr)
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    failed = True
                setattr(self, attr, -1)
        check(not failed, "cleanup-failed")


def _blob(row, name, cap):
    value = row[name]
    check(type(value) is str and len(value) % 2 == 0 and 0 < len(value) <= 2 * cap
          and re.fullmatch("[0-9a-f]+", value) is not None, "payload-invalid")
    raw = bytes.fromhex(value)
    hash_key = {"raw_bytes": "raw_sha256", "canonical_bytes": "canonical_sha256",
                "record_bytes": "record_sha256", "key_bytes": "key_sha256",
                "manifest_bytes": "manifest_sha256"}[name]
    check(sha(raw) == row[hash_key], "payload-invalid")
    return raw


def _typed_capture(capture):
    from adapters.demo_read_odbc import PASS, QUERIES
    exact(capture, " ".join(PASS))
    charged = 0
    for operation in PASS:
        query = QUERIES[operation]
        rows = capture[operation]
        check(type(rows) is list and len(rows) <= query.max_rows, "bounds-exceeded")
        for row in rows:
            exact(row, " ".join(name for name, _ in query.columns))
            for name, kind in query.columns:
                value = row[name]
                if operation.startswith("Q"):
                    nullable = ((operation, name) in (
                        ("Q5", "principal_id"), ("Q6", "collation_name"),
                        ("Q11a", "filter_definition")))
                    check(value is not None or nullable, "schema-mismatch")
                check(value is None or
                      (type(value) is str if kind in (1, -9, -3) else
                       type(value) is bool if kind == -7 else type(value) is int),
                      "payload-invalid")
        charged += len(canonical({operation: rows}))
        check(charged <= 512 * 1024, "bounds-exceeded")


def _validate_capture(capture, inputs):
    """Pure current-observation validation; intentionally no validate_dynamic."""
    from adapters.demo_read_odbc import (
        COLUMNS,
        DEMO_COUNTS,
        METADATA,
        PRIMARY,
        normalize_schema,
    )
    from adapters.demo_read_odbc import TABLES as ORIGINAL
    _typed_capture(capture)
    population, target, bundle, baseline = (
        inputs[k] for k in ("population", "target", "bundle", "baseline"))
    identity = capture["identity"]
    check(len(identity) == 1, "target-mismatch")
    check(identity[0]["database_name"] == population["profile"]["database"]
          and identity[0]["principal_name"] == population["expected_sql_principal"],
          "target-mismatch")
    check(identity[0]["database_collation"] == target["database_collation"]
          and identity[0]["schema_owner"] == "dbo", "target-mismatch")
    check(identity[0]["view_definition"] == 1, "permission-denied")
    for table in ORIGINAL + TABLES:
        check(capture["permission:" + table] == [{"can_select": 1}], "permission-denied")
    metadata = {k: capture[k] for k in METADATA}
    check(metadata["Q12a"] == [{"explicit_permission_count": 0}], "schema-mismatch")
    internal_inventory = _internal_inventory(metadata["Q12b"], "schema-mismatch")
    check(canonical(internal_inventory) == canonical(inputs["expected_internal_inventory"]),
          "schema-mismatch")
    schema = normalize_schema(metadata, target["database_collation"])
    check(schema == bundle["manifests"]["migration"]["after_inventory"]
          and digest(schema) == baseline["schema_sha256"], "schema-mismatch")
    tables = {}
    for table in ORIGINAL:
        check(capture["Q13:" + table] == [{"has_rows": 0}], "payload-invalid")
        tables[table] = []
    for table, count in DEMO_COUNTS.items():
        check(capture["count:" + table] == [{"row_count": count}], "payload-invalid")
        rows = capture["rows:" + table]
        check(len(rows) == count, "payload-invalid")
        keys = []
        for row in rows:
            exact(row, " ".join(COLUMNS[table]))
            for name, value in row.items():
                check(value is not None or name in ("definition_id", "evidence_kind"),
                      "payload-invalid")
                if name.endswith("_sha256"):
                    hash_value(value, "payload-invalid")
                elif name in ("run_id", "import_id"):
                    uuid(value)
            keys.append(canonical([row[k] for k in PRIMARY[table]]))
        check(len(set(keys)) == count, "payload-invalid")
        # SQL uniqueidentifier ordering is engine-defined, not lexicographic UUID order.
        if table != "DemoImportReceipt":
            check(keys == sorted(keys), "payload-invalid")
        tables[table] = rows
    demo_rows_hash = digest({t: tables[t] for t in TABLES})
    check(demo_rows_hash == baseline["demo_rows_sha256"], "drift-detected")
    projection_hash = digest(projection(schema, tables))
    check(projection_hash == baseline["projection_sha256"], "drift-detected")
    extension = tables["DemoExtension"][0]
    migration = bundle["manifests"]["migration"]
    check(extension["extension_id"] == EXTENSION
          and extension["migration_sha256"] == migration["sql_sha256"]
          and extension["manifest_sha256"] == sha(bundle["raw"]["migration"])
          and extension["base_schema_sha256"] == migration["base_schema_sha256"],
          "payload-invalid")
    _id(extension["operator_reference"], "payload-invalid")
    receipts = {r["checkpoint"]: r for r in tables["DemoImportReceipt"]}
    check(set(receipts) == {"definitions", "instances"}, "payload-invalid")
    check(len({extension["run_id"]} | {r["run_id"] for r in receipts.values()}) == 3,
          "payload-invalid")
    for checkpoint, receipt in receipts.items():
        check(receipt["extension_id"] == extension["extension_id"], "payload-invalid")
        raw_manifest = _blob(receipt, "manifest_bytes", 131072)
        check(raw_manifest == bundle["raw"][checkpoint], "payload-invalid")
        manifest = bundle["manifests"][checkpoint]
        check(receipt["payload_sha256"] == manifest["payload_sha256"]
              and receipt["catalog_sha256"] == manifest["catalog_sha256"]
              and receipt["row_count"] == (1 if checkpoint == "definitions" else 6),
              "payload-invalid")
        _id(receipt["operator_reference"], "payload-invalid")
    check(utc(extension["installed_at_utc"]) <= utc(receipts["definitions"]["recorded_at_utc"])
          <= utc(receipts["instances"]["recorded_at_utc"]), "payload-invalid")
    catalog_row = tables["DemoCatalog"][0]
    check(catalog_row["catalog_id"] == "quartermaster-supply-chain"
          and catalog_row["catalog_version"] == "0.1.0"
          and catalog_row["status"] == "draft"
          and catalog_row["import_id"] == receipts["definitions"]["import_id"],
          "payload-invalid")
    raw_catalog = _blob(catalog_row, "raw_bytes", 65536)
    canonical_catalog = _blob(catalog_row, "canonical_bytes", 65536)
    catalog = decode(raw_catalog, 65536)
    check(canonical(catalog) == canonical_catalog
          and raw_catalog == bundle["artifacts"][CATALOG]
          and catalog_row["schema_sha256"] == sha(bundle["artifacts"][SCHEMA])
          and catalog_row["validator_sha256"] == sha(bundle["artifacts"][VALIDATOR])
          and catalog_row["canonical_sha256"] == receipts["definitions"]["catalog_sha256"],
          "payload-invalid")
    validate_draft(catalog, bundle["artifacts"][SCHEMA])
    check(catalog["governance"]["status"] == "draft", "payload-invalid")
    documents = {}
    for row in tables["DemoRecord"]:
        check(row["catalog_id"] == catalog_row["catalog_id"]
              and row["catalog_version"] == catalog_row["catalog_version"]
              and row["import_id"] == receipts["instances"]["import_id"]
              and row["source_id"] == "quartermaster-gold"
              and row["as_of_date"] == "2026-12-01", "payload-invalid")
        key_raw = _blob(row, "key_bytes", 2048)
        record_raw = _blob(row, "record_bytes", 8192)
        doc, key = decode(record_raw, 8192), decode(key_raw, 2048)
        check(canonical(doc) == record_raw and canonical(key) == key_raw
              and doc["key"] == key and doc["record_id"] == row["record_id"]
              and doc["kind"] == row["record_kind"]
              and doc["definition_id"] == row["definition_id"]
              and doc["evidence_kind"] == row["evidence_kind"]
              and doc["source_id"] == row["source_id"] and doc["as_of_date"] == row["as_of_date"]
              and row["record_id"] not in documents, "payload-invalid")
        documents[row["record_id"]] = doc
    check(set(documents) == set(ROLES), "payload-invalid")
    ordered = [documents[r] for r in ROLES]
    # Pinned manifest is an expectation only: the result below keeps decoded SQL bytes.
    check(canonical(ordered) == canonical(bundle["manifests"]["instances"]["records"])
          and digest(ordered) == receipts["instances"]["payload_sha256"], "payload-invalid")
    provenance = {
        "extension_id": extension["extension_id"], "catalog_id": catalog_row["catalog_id"],
        "catalog_version": catalog_row["catalog_version"], "catalog_status": catalog_row["status"],
        "source_id": documents["supplier"]["source_id"],
        "catalog_raw_sha256": catalog_row["raw_sha256"],
        "catalog_canonical_sha256": catalog_row["canonical_sha256"],
        "schema_sha256": catalog_row["schema_sha256"],
        "validator_sha256": catalog_row["validator_sha256"],
        "receipts": [{k: receipts[stage][k] for k in (
            "checkpoint", "import_id", "run_id", "recorded_at_utc", "manifest_sha256",
            "payload_sha256", "catalog_sha256", "row_count")}
            for stage in ("definitions", "instances")],
        "records": [{k: next(row for row in tables["DemoRecord"] if row["record_id"] == role)[k]
                     for k in ("record_id", "key_sha256", "record_sha256")} for role in ROLES],
        "endpoint_links": sum(len(d["endpoints"]) for d in ordered),
        "evidence_input_links": sum(len(d["input_links"]) for d in ordered),
        "dataset_version": documents["direct-dependency"]["payload"]["dataset-version"],
        "calculation_version": documents["direct-dependency"]["payload"]["calculation-version"],
        "projection_sha256": projection_hash, "demo_rows_sha256": demo_rows_hash,
        "baseline_sha256": inputs["admission"]["baseline_sha256"],
    }
    validated = ValidatedSqlCapture(canonical_catalog, canonical(ordered), canonical(provenance))
    project_dependency(validated)
    return validated


def validate_capture(capture, inputs) -> ValidatedSqlCapture:
    """Strict validator for injected/acquired rows; no raw exception escapes."""
    from jsonschema.exceptions import SchemaError, ValidationError

    try:
        return _validate_capture(capture, inputs)
    except ReadError:
        raise
    except DemoError as exc:
        raise ReadError("payload-invalid" if exc.code == "approval-denied"
                        else failure_code(exc)) from None
    except (AttributeError, LookupError, TypeError, ValueError, SchemaError, ValidationError):
        raise ReadError("payload-invalid") from None


def _project_dependency(validated_sql_capture):
    """Resolve the finite group from stored keys/links, with no admission claim."""
    check(type(validated_sql_capture) is ValidatedSqlCapture, "payload-invalid")
    catalog = decode(validated_sql_capture.catalog_bytes, 65536)
    docs_list = decode(validated_sql_capture.documents_bytes)
    check(type(docs_list) is list and len(docs_list) == 6, "payload-invalid")
    docs = {d["record_id"]: d for d in docs_list}
    check(set(docs) == set(ROLES), "payload-invalid")
    entities = {e["id"]: e for e in catalog["entity_types"]}
    relations = {r["id"]: r for r in catalog["relationship_types"]}
    check(set(entities) == set(ROLES[:3]) and set(relations) == set(ROLES[3:5]),
          "payload-invalid")
    for role, doc in docs.items():
        check(doc["mode"] == "i2-draft-demo" and doc["is_synthetic"] is True
              and doc["source_id"] == "quartermaster-gold"
              and doc["as_of_date"] == "2026-12-01", "payload-invalid")
        if role in entities:
            entity = entities[role]
            check(doc["kind"] == "entity"
                  and doc["key"] == [[key, "string", doc["payload"][key]]
                                     for key in entity["key"]]
                  and doc["endpoints"] == [] and doc["input_links"] == [], "payload-invalid")
        if role in relations:
            relation = relations[role]
            check(doc["kind"] == "relationship" and len(doc["endpoints"]) == 2,
                  "payload-invalid")
            directions = {e["direction"]: e["record_id"] for e in doc["endpoints"]}
            check(set(directions) == {"source", "target"}, "payload-invalid")
            key = []
            for direction in ("source", "target"):
                endpoint = docs[directions[direction]]
                entity_id = relation[direction]["entity_type_id"]
                check(endpoint["record_id"] == entity_id and entity_id in entities,
                      "payload-invalid")
                mapping = relation[direction]["key_columns"]
                check(set(mapping) == set(entities[entity_id]["key"]), "payload-invalid")
                for name, kind, value in endpoint["key"]:
                    check(mapping[name] ==
                          entities[entity_id]["binding"]["property_columns"][name],
                          "payload-invalid")
                    key.append([direction + "." + name, kind, value])
            check(doc["key"] == key and directions["target"] == "part"
                  and doc["input_links"] == [], "payload-invalid")
    evidence = docs["direct-dependency"]
    check(evidence["kind"] == "evidence" and evidence["endpoints"] == []
          and evidence["input_links"] == [{"role": r, "record_id": r} for r in ROLES[:5]],
          "payload-invalid")
    supplier, part, program, requires = (docs[r]["payload"] for r in
                                        ("supplier", "part", "program", "requires"))
    payload = evidence["payload"]
    for name, value in {
        **supplier, **part, **program, **requires,
        "as-of-date": docs["requires"]["as_of_date"],
    }.items():
        check(name in payload and type(payload[name]) is type(value)
              and payload[name] == value, "payload-invalid")
    check(type(requires["bom-quantity"]) is int and requires["bom-quantity"] == 2
          and part["sole-source"] is True and payload["is-synthetic"] is True
          and payload["schedule-impact-calculated"] is False, "payload-invalid")
    source = next(s for s in catalog["sources"] if s["id"] == docs["supplier"]["source_id"])
    check(source["snapshot"]["value"] == payload["as-of-date"]
          and source["dataset_version"] == payload["dataset-version"] ==
          "quartermaster-starter-v1"
          and source["calculation_version"] == payload["calculation-version"] ==
          "direct-dependency-v1", "payload-invalid")
    for definition in list(entities.values()) + list(relations.values()):
        check(definition["binding"]["source_id"] == source["id"]
              and definition["binding"]["object_schema"] == payload["object-schema"]
              and definition["binding"]["object_name"] == payload["object-name"],
              "payload-invalid")
    result = Dependency(supplier["supplier-id"], part["part-number"], program["program-id"],
                        requires["bom-id"], requires["bom-quantity"], part["sole-source"],
                        docs["requires"]["as_of_date"])
    check((result.supplier_id, result.part_number, result.program_id, result.bom_id) ==
          ("DEMO-SUP-001", "DEMO-PART-001", "DEMO-PROG-001", "DEMO-BOM-001"),
          "payload-invalid")
    return result


def project_dependency(validated_sql_capture: ValidatedSqlCapture) -> Dependency:
    """Pure row/link projection, separate from read admission and read success."""
    try:
        return _project_dependency(validated_sql_capture)
    except ReadError:
        raise
    except DemoError as exc:
        raise ReadError(failure_code(exc)) from None
    except (AttributeError, LookupError, TypeError, ValueError):
        raise ReadError("payload-invalid") from None


def _supervise(inputs, deadline, cli_runner, session_factory):
    """Both public entry points use this path; native work never runs in parent."""
    import multiprocessing

    from adapters.demo_read_odbc import PASS, worker

    context = multiprocessing.get_context("fork")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=worker, args=(
        child, inputs, deadline - 5, cli_runner, session_factory))
    process.daemon = False
    passes, dispatches = [{}, {}], []
    result = {"code": "sql-failed", "cleanup_code": None,
              "closed": False, "rollback_confirmed": False, "worker_dead": False}
    process.start()
    child.close()
    # Connection.send_bytes uses a signed network-order 4-byte length for these
    # bounded messages. Read it incrementally: recv_bytes after poll could block
    # forever on a partial frame and defeat the parent watchdog.
    os.set_blocking(parent.fileno(), False)
    buffer = bytearray()
    expected = None
    end = min(deadline - 5, time.monotonic() + 5)
    charged = [0, 0]
    cleanup = False
    try:
        while True:
            remaining = min(end, deadline) - time.monotonic()
            check(remaining > 0, "timeout")
            if expected is None and len(buffer) >= 4:
                expected = struct.unpack("!i", bytes(buffer[:4]))[0]
                del buffer[:4]
                check(0 < expected <= 2 * 1024 * 1024, "bounds-exceeded")
            if expected is not None and len(buffer) >= expected:
                raw = bytes(buffer[:expected])
                del buffer[:expected]
                expected = None
                message = decode(raw, 2 * 1024 * 1024)
            else:
                ready, _, _ = select.select([parent.fileno()], [], [], min(remaining, 0.1))
                if ready:
                    chunk = os.read(parent.fileno(), 65536)
                    check(bool(chunk), "sql-failed")
                    check(len(buffer) + len(chunk) <= 2 * 1024 * 1024 + 65540,
                          "bounds-exceeded")
                    buffer.extend(chunk)
                    continue
                check(process.is_alive(), "sql-failed")
                continue
            event = message.get("event")
            if event == "dispatch":
                exact(message, "event operation seconds")
                check(not cleanup and type(message["operation"]) is str
                      and type(message["seconds"]) is int
                      and message["seconds"] in (15, 25, 45), "sql-failed")
                from adapters.demo_read_odbc import CONTROLS, QUERIES
                operation = message["operation"]
                statement = (QUERIES[operation].sql if operation in QUERIES
                             else CONTROLS.get(operation))
                check(statement is not None or operation in ("identity", "connect"),
                      "sql-failed")
                dispatches.append({
                    "operation": operation, "started_at_utc": now(),
                    "maximum_seconds": message["seconds"],
                    "sql_sha256": sha(statement.encode()) if statement else None,
                })
                check(len(dispatches) <= 256, "bounds-exceeded")
                check_window(inputs["admission"])
                end = min(deadline - 5, time.monotonic() + message["seconds"] + 0.5)
            elif event == "observation":
                exact(message, "event pass operation rows")
                index, operation = message["pass"], message["operation"]
                check(type(index) is int and index in (0, 1)
                      and operation in PASS and operation not in passes[index], "sql-failed")
                check(operation == PASS[len(passes[index])], "sql-failed")
                charged[index] += len(canonical({operation: message["rows"]}))
                check(charged[index] <= 512 * 1024, "bounds-exceeded")
                passes[index][operation] = message["rows"]
            elif event == "cleanup":
                exact(message, "event seconds")
                check(not cleanup and message["seconds"] == 5, "sql-failed")
                cleanup = True
                end = min(deadline, time.monotonic() + 5)
            elif event == "finished":
                exact(message, "event result")
                check(cleanup and type(message["result"]) is dict, "sql-failed")
                result.update(message["result"])
                break
            else:
                raise ReadError("sql-failed")
        process.join(max(0, min(1, deadline - time.monotonic())))
        check(not process.is_alive() and process.exitcode == 0, "cleanup-failed")
        result["worker_dead"] = True
    except BaseException as exc:  # noqa: BLE001 -- Contain worker/cancellation failures before teardown.
        result["code"] = failure_code(exc)
    finally:
        if process.is_alive():
            # Specific worker group only. No shell, process-name killing or retries.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            # setsid may not yet have run if worker startup failed.
            process.terminate()
            process.join(0.2)
            # Kill remaining members even if the group leader exited on TERM.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if process.is_alive():
                process.kill()
                process.join(0.5)
            result["cleanup_code"] = result["cleanup_code"] or "cleanup-failed"
            result["closed"] = False
        result["worker_dead"] = not process.is_alive()
        parent.close()
        if result["worker_dead"]:
            result["worker_exitcode"] = process.exitcode
            process.close()
        else:
            # A pathological uninterruptible process must not release exclusion.
            # Removed from the evidence projection by consume; never serialized.
            result["_unreaped_process"] = process
    result["passes"], result["dispatches"] = passes, dispatches
    return result


def consume(*, enabled=False, config_path=None, admission_path=None,
            cli_runner=None, session_factory=None) -> DemoReadOutcome:
    """One explicit, default-off, supervised current-state read; never retries."""
    if enabled is False:
        return DemoReadOutcome("disabled", code="disabled")
    if enabled is not True:
        return DemoReadOutcome("rejected", code="request-invalid")
    started, deadline = now(), time.monotonic() + 180
    custody = inputs = validated = dependency = None
    unreaped_process = None
    run_id = evidence_hash = None
    stage = "request-invalid"
    failure = None
    evidence = {}
    try:
        syntactic_paths(config_path, admission_path)
        check((cli_runner is None or callable(cli_runner))
              and (session_factory is None or callable(session_factory)), "request-invalid")
        stage = "config-invalid"
        inputs = _load_inputs(config_path, admission_path)
        stage = "custody-invalid"
        custody = _ReadCustody(inputs)
        custody.open()
        stage = "evidence-failed"
        custody.reserve()
        run_id = inputs["admission"]["run_id"]
        stage = "sql-failed"
        check_window(inputs["admission"])
        observation = _supervise(inputs, deadline, cli_runner, session_factory)
        unreaped_process = observation.pop("_unreaped_process", None)
        if unreaped_process is not None:
            observation["lock_retained_until_worker_death"] = True
        evidence.update(observation)
        from adapters.demo_read_odbc import PASS

        if (observation["code"] == "schema-mismatch"
                and all(set(capture) == set(PASS) for capture in observation["passes"])):
            # The unchanged worker validates B before comparing it with A.
            # Preserve A's approved checks, then classify exact A/B drift first.
            validate_capture(observation["passes"][0], inputs)
            check(canonical(observation["passes"][0]) == canonical(observation["passes"][1]),
                  "drift-detected")
        if observation["code"] is not None:
            raise ReadError(observation["code"])
        check(observation["worker_dead"] and observation["closed"], "cleanup-failed")
        check(observation["rollback_confirmed"], "rollback-unconfirmed")
        check(canonical(observation["passes"][0]) == canonical(observation["passes"][1]),
              "drift-detected")
        validated = validate_capture(observation["passes"][0], inputs)
        validate_capture(observation["passes"][1], inputs)
        dependency = project_dependency(validated)
        check_window(inputs["admission"])
        check(time.monotonic() < deadline, "timeout")
        custody.recheck()
    except BaseException as exc:  # noqa: BLE001 -- Redact unknown collaborators; always finalize custody.
        failure = failure_code(exc) if isinstance(exc, (ReadError, DemoError)) else (
            "cancelled" if isinstance(exc, (KeyboardInterrupt, SystemExit)) else stage)
    finally:
        if custody is not None and custody.reserved:
            try:
                custody.recheck()
            except BaseException:  # noqa: BLE001 -- Interrupted recheck must not skip evidence/lock cleanup.
                failure = failure or "custody-invalid"
                evidence["ledger_recheck_failed"] = True
            evidence.update({
                "format": "i2-demo-read-evidence-v1", "run_id": run_id,
                "admission": inputs["admission"], "input_hashes": inputs["input_hashes"],
                "target": inputs["target"],
                "expected_identity": {k: inputs["population"][k] for k in (
                    "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                    "expected_sql_principal")},
                "baseline": inputs["baseline"],
                "started_at_utc": started, "completed_at_utc": now(),
                "code": failure, "validation": "matched-current-state-only"
                if failure is None else "not-accepted",
                "dependency": asdict(dependency) if failure is None else None,
                "provenance": decode(validated.provenance_bytes)
                if failure is None and validated else None,
                "historical_ledger_before_sha256":
                    inputs["baseline"]["historical_ledger"]["file_sha256"],
                "historical_ledger_after_sha256":
                    inputs["baseline"]["historical_ledger"]["file_sha256"]
                    if not evidence.get("ledger_recheck_failed") else None,
                "limitations": LIMITATIONS,
            })
            try:
                evidence_hash = custody.evidence(evidence)
            except BaseException:  # noqa: BLE001 -- Evidence interruption must still release owned custody.
                failure = "evidence-failed"
                evidence_hash = None
        if custody is not None:
            if unreaped_process is not None:
                import threading

                def release_after_death(process=unreaped_process, held=custody):
                    try:
                        process.join()
                        # No SQL, file amendments, evidence repair or retry.
                        if not process.is_alive():
                            try:
                                held.close()
                            finally:
                                process.close()
                    except BaseException:  # noqa: BLE001, S110 -- Already failed; retain unreleased custody.
                        # No retry or exception log; any unreleased fd stays held
                        # until process exit. The caller already reports failure.
                        pass
                threading.Thread(target=release_after_death, daemon=True).start()
                failure = failure or "cleanup-failed"
            else:
                try:
                    custody.close()
                except BaseException:  # noqa: BLE001 -- Preserve redacted failure even if cleanup is interrupted.
                    failure = failure or "cleanup-failed"
    if failure is None:
        try:
            check_window(inputs["admission"])
            check(time.monotonic() < deadline, "timeout")
            check(evidence_hash is not None, "evidence-failed")
        except (DemoError, ReadError, KeyboardInterrupt, SystemExit) as exc:
            failure = failure_code(exc)
    if failure is not None:
        return DemoReadOutcome("read-failed" if run_id else "rejected", run_id=run_id,
                               code=failure, evidence_sha256=evidence_hash)
    return DemoReadOutcome("consumed-current-state-only", run_id=run_id,
                           dependency=dependency, _provenance_bytes=validated.provenance_bytes,
                           evidence_sha256=evidence_hash)


def public_summary(outcome):
    """The CLI's entire allowlisted, redacted ≤4KiB output surface."""
    from adapters.demo_read_odbc import DEMO_COUNTS
    success = outcome.outcome == "consumed-current-state-only"
    return {
        "mode": outcome.mode, "outcome": outcome.outcome, "run_id": outcome.run_id,
        "code": outcome.code, "evidence_sha256": outcome.evidence_sha256,
        "limitations": outcome.limitations,
        "counts": dict(DEMO_COUNTS) if success else {},
        "snapshot": outcome.dependency.as_of_date if success else None,
        "quantity": outcome.dependency.bom_quantity if success else None,
    }
