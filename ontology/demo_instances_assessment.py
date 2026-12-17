"""Bounded offline inspection of retained instances evidence; never clearance.

This module intentionally duplicates small read-only validators.  It does not
load any operational module, source tree, embedded reference, or ledger machine.
Expected hashes and review labels are caller-supplied human trust bindings.
"""

import hashlib
import json
import os
import re
import stat
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

Hash = str
Id = str
FixedAssessmentCode = Literal[
    "hold-unresolved", "request-invalid", "custody-invalid", "bounds-exceeded",
    "artifact-mismatch", "json-invalid", "ledger-invalid", "context-invalid",
    "provenance-invalid", "reconciliation-invalid", "read-invalid",
    "binding-mismatch", "input-changed", "cancelled", "assessment-failed",
]


@dataclass(frozen=True, slots=True)
class ProtectedRef:
    path: str = field(repr=False)
    sha256: Hash = field(repr=False)


@dataclass(frozen=True, slots=True)
class AssessmentExpectations:
    review_reference: Id = field(repr=False)
    read_approval_reference: Id = field(repr=False)
    reconciliation_review_reference: Id = field(repr=False)
    historical_read_config_sha256: Hash = field(repr=False)


@dataclass(frozen=True, slots=True)
class AssessmentInputs:
    historical_ledger: ProtectedRef = field(repr=False)
    instances_proof: ProtectedRef = field(repr=False)
    accepted_read: ProtectedRef = field(repr=False)
    reconciliation: ProtectedRef = field(repr=False)
    read_config: ProtectedRef = field(repr=False)
    baseline: ProtectedRef = field(repr=False)
    admission: ProtectedRef = field(repr=False)
    reader_provenance: ProtectedRef = field(repr=False)
    expectations: AssessmentExpectations = field(repr=False)


@dataclass(frozen=True, slots=True)
class HistoricalGap:
    commit_ack_sequence: Literal[55]
    proof_size_bytes: Literal[0]
    terminal_present: Literal[False]
    session_closure: Literal["unproven"]


@dataclass(frozen=True, slots=True)
class CurrentSummary:
    counts: tuple[Literal[1], Literal[2], Literal[1], Literal[6]]
    catalog_status: Literal["draft"]
    quantity: Literal[2]
    snapshot: Literal["2026-12-01"]
    read_cleanup_confirmed: Literal[True]
    read_worker_exitcode: Literal[0]


@dataclass(frozen=True, slots=True)
class InstancesAssessment:
    format: Literal["i2-demo-instances-assessment-v1"]
    outcome: Literal["current-state-corroborated-hold-unresolved", "rejected"]
    code: FixedAssessmentCode
    write_hold: Literal[True]
    authoritative: Literal[False]
    history: HistoricalGap | None
    current: CurrentSummary | None
    limitations: tuple[str, ...]


_LIMITATIONS = (
    "offline-assessment-only", "human-reviewed-hash-bindings-not-signatures",
    "synthetic-current-state-only", "draft-not-publication-or-authority",
    "instances-historical-proof-missing", "historical-session-closure-unproven",
    "write-hold-remains",
)
_READ_LIMITATIONS = (
    "synthetic-current-state-only", "one-synthetic-group-only",
    "draft-not-publication-or-authority", "not-gold-readiness",
    "no-schedule-impact", "no-source-history",
    "instances-historical-proof-missing", "historical-session-closure-unproven",
    "write-hold-remains",
)
_ORIGINALS = (
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity",
    "CatalogVersion", "CatalogRevision", "Release", "ReleaseSource",
    "RecordContract", "UseCase", "AssignmentRevision", "SourceSnapshot",
    "Dataset", "DatasetState", "IngestRun", "CalculationRun", "ExecutionBinding",
    "BindingRevision", "ManagedRecord", "RecordRevision", "RecordSegment",
    "RelationshipEndpoint", "EvidenceLink", "DatasetRecord", "DatasetMember",
    "GroupHistory", "HistoryStatus", "AuditTarget", "MutationReceipt",
)
_DEMOS = ("DemoExtension", "DemoImportReceipt", "DemoCatalog", "DemoRecord")
_TABLES = _ORIGINALS + _DEMOS
_COUNTS = (1, 2, 1, 6)
_ROLES = ("supplier", "part", "program", "supplies", "requires", "direct-dependency")
_CAPS = (262144, 0, 2097152, 2097152, 16384, 32768, 16384, 32768)
_EMPTY_HASH = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
_REVISION = "305e70102633c8b045f2bb93a9cedc1d597a9557"
_EXTENSION = "i2-draft-demo-1"
_CATALOG = "quartermaster-supply-chain"
_VERSION = "0.1.0"
_SOURCE = "quartermaster-gold"
_DATE = "2026-12-01"

# Finite metadata schemas copied as data at authoring time only.  SQL BIT is
# bool, integer SQL types are int, and character SQL types are str.
_METADATA = {
    "Q2": (("schema_id", int), ("principal_id", int), ("exact_name", int)),
    "Q3": (("object_id", int), ("schema_id", int), ("parent_object_id", int),
           ("type", str), ("is_ms_shipped", bool)),
    "Q4": (("object_id", int), ("parent_class", int), ("is_disabled", bool)),
    "Q5": (("object_id", int), ("parent_object_id", int), ("name", str),
           ("type", str), ("principal_id", int)),
    "Q6": (("object_id", int), ("column_id", int), ("name", str),
           ("type_schema", str), ("type_name", str), ("system_type_id", int),
           ("user_type_id", int), ("max_length", int), ("precision", int),
           ("scale", int), ("collation_name", str), ("is_nullable", bool),
           ("is_identity", bool), ("is_computed", bool), ("is_rowguidcol", bool),
           ("is_sparse", bool), ("default_object_id", int), ("rule_object_id", int),
           ("generated_always_type", int)),
    "Q7": (("parent_object_id", int), ("object_id", int), ("name", str),
           ("type", str), ("unique_index_id", int), ("is_system_named", bool)),
    "Q8": (("parent_object_id", int), ("object_id", int), ("name", str),
           ("parent_column_id", int), ("definition", str), ("is_disabled", bool),
           ("is_not_trusted", bool), ("is_not_for_replication", bool),
           ("uses_database_collation", bool), ("is_system_named", bool)),
    "Q9": (("object_id", int), ("name", str), ("parent_object_id", int),
           ("referenced_object_id", int), ("key_index_id", int),
           ("delete_referential_action", int), ("update_referential_action", int),
           ("is_disabled", bool), ("is_not_trusted", bool),
           ("is_not_for_replication", bool), ("is_system_named", bool)),
    "Q10": tuple((n, int) for n in (
        "constraint_object_id", "constraint_column_id", "parent_object_id",
        "parent_column_id", "referenced_object_id", "referenced_column_id")),
    "Q11a": (("object_id", int), ("index_id", int), ("name", str), ("type", int),
             ("is_unique", bool), ("is_primary_key", bool),
             ("is_unique_constraint", bool), ("has_filter", bool),
             ("filter_definition", str), ("is_disabled", bool),
             ("is_hypothetical", bool), ("ignore_dup_key", bool)),
    "Q11b": (("object_id", int), ("index_id", int), ("index_column_id", int),
             ("column_id", int), ("key_ordinal", int),
             ("is_descending_key", bool), ("is_included_column", bool)),
    "Q12a": (("explicit_permission_count", int),),
    "Q12b": (("object_id", int), ("parent_id", int), ("internal_type", int)),
}
_NULLABLE = {("Q5", "principal_id"), ("Q6", "collation_name"),
             ("Q11a", "filter_definition")}
_PASS_KEYS = (
    ("identity",) + tuple("permission:" + t for t in _TABLES)
    + tuple(_METADATA) + tuple("Q13:" + t for t in _ORIGINALS)
    + tuple(k + ":" + t for k in ("count", "rows") for t in _DEMOS)
)
_PRIMARY = {
    "DemoExtension": ("extension_id",), "DemoImportReceipt": ("import_id",),
    "DemoCatalog": ("catalog_id", "catalog_version"),
    "DemoRecord": ("catalog_id", "catalog_version", "record_id"),
}
_COLUMNS = {
    "DemoExtension": (
        "extension_id", "migration_sha256", "manifest_sha256",
        "base_schema_sha256", "run_id", "installed_at_utc", "operator_reference"),
    "DemoImportReceipt": (
        "import_id", "extension_id", "checkpoint", "run_id", "manifest_bytes",
        "manifest_sha256", "payload_sha256", "catalog_sha256", "row_count",
        "recorded_at_utc", "operator_reference"),
    "DemoCatalog": (
        "catalog_id", "catalog_version", "import_id", "status", "raw_bytes",
        "raw_sha256", "canonical_bytes", "canonical_sha256",
        "schema_sha256", "validator_sha256"),
    "DemoRecord": (
        "catalog_id", "catalog_version", "record_id", "import_id", "record_kind",
        "definition_id", "evidence_kind", "source_id", "as_of_date",
        "key_bytes", "key_sha256", "record_bytes", "record_sha256"),
}


class _Reject(Exception):
    def __init__(self, code: FixedAssessmentCode):
        self.code = code
        super().__init__()


def _need(condition, code):
    if not condition:
        raise _Reject(code)


def _keys(value, names, code):
    _need(type(value) is dict and value.keys() == set(names), code)


def _equal(left, right, code="binding-mismatch"):
    # Canonical equality distinguishes bool/int, including nested values.
    _need(_canonical(left) == _canonical(right), code)


def _canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hash(value, code):
    _need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, code)


def _text(value, code, limit=4096):
    _need(type(value) is str, code)
    _need(not any(0xD800 <= ord(c) <= 0xDFFF for c in value), code)
    _need(len(value.encode("utf-8")) <= limit, code)


def _id(value, code, limit=128):
    _need(type(value) is str and 1 <= len(value) <= limit
          and all(32 <= ord(c) <= 126 for c in value), code)


def _uuid(value, code):
    _need(type(value) is str, code)
    try:
        _need(str(UUID(value)) == value, code)
    except (ValueError, AttributeError):
        raise _Reject(code) from None


def _utc(value, code):
    _need(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z",
        value) is not None, code)
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError:
        raise _Reject(code) from None


def _interval(value, code, bounded=False):
    start = _utc(value["not_before_utc"], code)
    end = _utc(value["expires_utc"], code)
    seconds = (end - start).total_seconds()
    _need(seconds > 0 and (not bounded or seconds <= 1800), code)


def _path(value, code):
    _need(type(value) is str and len(value) <= 4096, code)
    _need(not any(ord(c) < 32 or 127 <= ord(c) <= 159 or 0xD800 <= ord(c) <= 0xDFFF
                  for c in value), code)
    _need(value.startswith("/") and len(value.encode("utf-8")) <= 4096, code)
    parts = value[1:].split("/")
    _need(1 <= len(parts) <= 64
          and all(p not in ("", ".", "..") and len(p.encode("utf-8")) <= 255
                  for p in parts), code)
    return parts


def _ref(value, code):
    _keys(value, ("path", "sha256"), code)
    _path(value["path"], code)
    _hash(value["sha256"], code)


def _integer(value, code, low=-(2**63), high=2**63 - 1):
    _need(type(value) is int and low <= value <= high, code)


class _Parser:
    def __init__(self):
        self.nodes = 0

    def decode(self, raw):
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeError:
            raise _Reject("json-invalid") from None
        _need(not text.startswith("\ufeff"), "json-invalid")
        depth, quoted, escaped = 0, False, False
        for ch in text:
            if quoted:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    quoted = False
            elif ch == '"':
                quoted = True
            elif ch in "[{":
                depth += 1
                _need(depth <= 32, "bounds-exceeded")
            elif ch in "]}":
                depth -= 1
        try:
            result = json.loads(
                text, object_pairs_hook=self._pairs, parse_int=self._int,
                parse_float=self._noninteger, parse_constant=self._noninteger)
        except (ValueError, UnicodeError, RecursionError):
            raise _Reject("json-invalid") from None
        self._tree(result)
        return result

    @staticmethod
    def _noninteger(_value):
        raise _Reject("json-invalid")

    @staticmethod
    def _int(value):
        # Bound before conversion, including on Python without digit limits.
        digits = value.removeprefix("-")
        _need(len(digits) <= 19, "bounds-exceeded")
        number = int(value)
        _integer(number, "bounds-exceeded")
        return number

    @staticmethod
    def _pairs(pairs):
        _need(len(pairs) <= 128, "bounds-exceeded")
        result = {}
        for key, value in pairs:
            _need(key not in result, "json-invalid")
            result[key] = value
        return result

    def _tree(self, value):
        self.nodes += 1
        _need(self.nodes <= 500000, "bounds-exceeded")
        if type(value) is dict:
            _need(len(value) <= 128, "bounds-exceeded")
            for key, child in value.items():
                self._string(key, 4096)
                self.nodes += 1
                _need(self.nodes <= 500000, "bounds-exceeded")
                self._tree(child)
        elif type(value) is list:
            _need(len(value) <= 2048, "bounds-exceeded")
            for child in value:
                self._tree(child)
        elif type(value) is str:
            self._string(value, 262144)
        else:
            _need(value is None or type(value) in (bool, int), "json-invalid")

    @staticmethod
    def _string(value, limit):
        _need(not any(0xD800 <= ord(c) <= 0xDFFF for c in value), "json-invalid")
        _need(len(value.encode("utf-8")) <= limit, "bounds-exceeded")


def _hex(value, cap, code):
    _need(type(value) is str and len(value) % 2 == 0
          and re.fullmatch(r"[0-9a-f]*", value) is not None, code)
    _need(len(value) <= cap * 2, "bounds-exceeded")
    return bytes.fromhex(value)


def _fingerprint(info):
    return tuple(getattr(info, name) for name in (
        "st_dev", "st_ino", "st_uid", "st_gid", "st_mode", "st_nlink",
        "st_size", "st_mtime_ns", "st_ctime_ns"))


class _Custody:
    """Only explicit no-follow descriptors; no locks, writes or path repair."""

    def __init__(self):
        self.fds = set()
        self.items = []
        self.close_failed = False
        self.cancelled = False
        self.uid = os.geteuid()

    def _open(self, path, flags, parent=None):
        fd = os.open(path, flags, dir_fd=parent)
        self.fds.add(fd)
        return fd

    def _close(self, fd):
        try:
            os.close(fd)
        except OSError:
            self.close_failed = True
        except (KeyboardInterrupt, SystemExit):
            self.cancelled = True
            self.close_failed = True
        except Exception:  # noqa: BLE001 - cleanup must continue without diagnostics
            self.close_failed = True
        finally:
            self.fds.discard(fd)

    def close(self):
        for fd in tuple(self.fds):
            self._close(fd)

    def walk(self, path, code):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
        directories = flags | os.O_DIRECTORY
        parts = _path(path, code)
        opened = []
        retained = False
        try:
            before = os.stat("/", follow_symlinks=False)
            parent = self._open("/", directories)
            opened.append(parent)
            _need(_fingerprint(before) == _fingerprint(os.fstat(parent)), code)
            ancestors = []
            for index in range(len(parts)):
                info = os.fstat(parent)
                immediate = index == len(parts) - 1
                _need(stat.S_ISDIR(info.st_mode), code)
                mode = stat.S_IMODE(info.st_mode)
                _need((info.st_uid == self.uid and mode == 0o700) if immediate
                      else (info.st_uid in (0, self.uid) and mode & 0o7022 == 0), code)
                ancestors.append(_fingerprint(info))
                name = parts[index]
                before = os.stat(name, dir_fd=parent, follow_symlinks=False)
                fd = self._open(name, flags if immediate else directories, parent)
                opened.append(fd)
                after = os.fstat(fd)
                _need(_fingerprint(before) == _fingerprint(after), code)
                if immediate:
                    _need(stat.S_ISREG(after.st_mode) and after.st_uid == self.uid
                          and stat.S_IMODE(after.st_mode) == 0o600
                          and after.st_nlink == 1, code)
                    for old in opened[:-2]:
                        self._close(old)
                    retained = True
                    return parent, fd, tuple(ancestors), _fingerprint(after)
                parent = fd
        except OSError:
            raise _Reject(code) from None
        except (NotImplementedError, AttributeError):
            raise _Reject(code) from None
        finally:
            if not retained:
                for fd in opened:
                    if fd in self.fds:
                        self._close(fd)

    @staticmethod
    def read(fd, cap, expected, code):
        try:
            _need(_fingerprint(os.fstat(fd)) == expected, code)
            _need(expected[6] <= cap, "bounds-exceeded")
            chunks, length = [], 0
            while length <= cap:
                chunk = os.read(fd, min(65536, cap + 1 - length))
                if not chunk:
                    break
                chunks.append(chunk)
                length += len(chunk)
            _need(length <= cap, "bounds-exceeded")
            _need(length == expected[6]
                  and _fingerprint(os.fstat(fd)) == expected, code)
            return b"".join(chunks)
        except OSError:
            raise _Reject(code) from None

    def snapshot(self, ref, cap):
        parent, fd, ancestors, info = self.walk(ref.path, "custody-invalid")
        identity = info[:2]
        _need(all(item[5][:2] != identity for item in self.items), "custody-invalid")
        raw = self.read(fd, cap, info, "input-changed")
        _need(sum(len(item[6]) for item in self.items) + len(raw) <= 6291456,
              "bounds-exceeded")
        _need(_sha(raw) == ref.sha256, "artifact-mismatch")
        self.items.append((ref, cap, parent, fd, ancestors, info, raw))
        return raw

    def stable(self):
        total = 0
        for ref, cap, parent, fd, ancestors, info, raw in self.items:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
            except OSError:
                raise _Reject("input-changed") from None
            again = self.read(fd, cap, info, "input-changed")
            total += len(again)
            _need(total <= 6291456, "bounds-exceeded")
            _need(again == raw and _sha(again) == ref.sha256, "input-changed")
            new_parent, new_fd, new_ancestors, new_info = self.walk(
                ref.path, "input-changed")
            try:
                parent_info = _fingerprint(os.fstat(parent))
            except OSError:
                raise _Reject("input-changed") from None
            _need(ancestors == new_ancestors and info == new_info
                  and parent_info == ancestors[-1],
                  "input-changed")
            self._close(new_fd)
            self._close(new_parent)


def _request(inputs):
    code = "request-invalid"
    _need(type(inputs) is AssessmentInputs, code)
    refs = (
        inputs.historical_ledger, inputs.instances_proof, inputs.accepted_read,
        inputs.reconciliation, inputs.read_config, inputs.baseline,
        inputs.admission, inputs.reader_provenance,
    )
    for ref in refs:
        _need(type(ref) is ProtectedRef, code)
        _path(ref.path, code)
        _hash(ref.sha256, code)
    _need(len({r.path for r in refs}) == 8, code)
    _need(inputs.instances_proof.sha256 == _EMPTY_HASH, code)
    exp = inputs.expectations
    _need(type(exp) is AssessmentExpectations, code)
    for label in (exp.review_reference, exp.read_approval_reference,
                  exp.reconciliation_review_reference):
        _id(label, code)
    _hash(exp.historical_read_config_sha256, code)
    return refs


def _context(config, baseline, admission):
    code = "context-invalid"
    _keys(config, ("format", "population_config", "baseline", "evidence_directory"), code)
    _need(config["format"] == "i2-demo-read-config-v1", code)
    for name in ("population_config", "baseline"):
        _ref(config[name], code)
    _path(config["evidence_directory"], code)
    _baseline(baseline, code)
    _admission(admission, code)


def _baseline(baseline, code):
    _keys(baseline, (
        "format", "population_config_sha256", "target_evidence_sha256",
        "reconciliation", "reconciliation_review_reference", "historical_ledger",
        "schema_sha256", "projection_sha256", "demo_rows_sha256",
        "historical_write_evidence", "historical_session_closure", "write_hold"), code)
    _need(baseline["format"] == "i2-demo-current-state-baseline-v1"
          and baseline["historical_write_evidence"] == "instances-proof-missing-terminal-absent"
          and baseline["historical_session_closure"] == "unproven"
          and baseline["write_hold"] is True, code)
    for name in ("population_config_sha256", "target_evidence_sha256", "schema_sha256",
                 "projection_sha256", "demo_rows_sha256"):
        _hash(baseline[name], code)
    _ref(baseline["reconciliation"], code)
    _id(baseline["reconciliation_review_reference"], code)
    ledger = baseline["historical_ledger"]
    _keys(ledger, ("path", "ledger_id", "genesis_sha256", "size_bytes", "file_sha256"), code)
    _path(ledger["path"], code)
    _uuid(ledger["ledger_id"], code)
    _hash(ledger["genesis_sha256"], code)
    _hash(ledger["file_sha256"], code)
    _integer(ledger["size_bytes"], code, 1, 262144)


def _admission(admission, code):
    _keys(admission, (
        "format", "purpose", "admission_id", "run_id", "config_sha256",
        "baseline_sha256", "query_set_sha256", "reader_source_sha256",
        "expected_operator_oid", "not_before_utc", "expires_utc",
        "max_attempts", "approval_reference"), code)
    _need(admission["format"] == "i2-demo-read-admission-v1"
          and admission["purpose"] == "current-state-demo-read-only", code)
    for name in ("admission_id", "run_id", "expected_operator_oid"):
        _uuid(admission[name], code)
    for name in ("config_sha256", "baseline_sha256", "query_set_sha256",
                 "reader_source_sha256"):
        _hash(admission[name], code)
    _integer(admission["max_attempts"], code, 1, 1)
    _id(admission["approval_reference"], code)
    _interval(admission, code, True)


def _permit(permit):
    code = "ledger-invalid"
    _need(type(permit) is dict, code)
    shared = {
        "permit_id", "run_id", "mode", "stage", "config_sha256",
        "expected_operator_oid", "operator_reference", "target_evidence_sha256",
        "expected_schema_sha256", "ledger_id", "ledger_genesis_sha256",
        "manifest_sha256", "not_before_utc", "expires_utc", "max_attempts",
        "approval_reference",
    }
    mode = permit.get("mode")
    _need(mode in ("migrate", "definitions", "instances", "recover-migration",
                   "inspect", "verify"), code)
    _need(permit.get("stage") in ("migration", "definitions", "instances",
                                 "migration-recovery"), code)
    if mode in ("inspect", "verify"):
        shared.add("expected_observed_projection_sha256")
    else:
        shared.update((
            "migration_sha256", "payload_sha256", "expected_before_projection_sha256",
            "expected_after_projection_sha256", "prior_verification_evidence_sha256",
            "import_id"))
    if mode == "recover-migration":
        shared.update(("failed_run_id", "failed_evidence_sha256", "diagnosis_sha256",
                       "reconciliation_sha256", "expected_ledger_tip_sha256"))
    _keys(permit, shared, code)
    for name, value in permit.items():
        if name.endswith("_sha256"):
            if name == "prior_verification_evidence_sha256" and value is None:
                _need(permit["stage"] in ("migration", "migration-recovery"), code)
            else:
                _hash(value, code)
        elif name in ("permit_id", "run_id", "expected_operator_oid", "ledger_id",
                      "failed_run_id", "import_id"):
            if name == "import_id" and value is None:
                _need(permit["stage"] in ("migration", "migration-recovery"), code)
            else:
                _uuid(value, code)
    _integer(permit["max_attempts"], code, 1, 1)
    _id(permit["operator_reference"], code)
    _id(permit["approval_reference"], code)
    _interval(permit, code, True)


def _ledger_decode(raw, parser):
    _need(raw.endswith(b"\n"), "ledger-invalid")
    lines = raw[:-1].split(b"\n")
    _need(len(lines) == 58, "ledger-invalid")
    decoded = []
    for line in lines:
        _need(len(line) <= 16384, "bounds-exceeded")
        value = parser.decode(line)
        _need(_canonical(value) == line, "ledger-invalid")
        decoded.append(value)
    return decoded, lines


def _ledger(values, lines):
    code = "ledger-invalid"
    genesis, records = values[0], values[1:]
    _keys(genesis, ("format", "ledger_id", "profile_sha256"), code)
    _need(genesis["format"] == "i2-draft-demo-ledger-v1", code)
    _uuid(genesis["ledger_id"], code)
    _hash(genesis["profile_sha256"], code)
    reserved, permits = {}, set()
    for index, record in enumerate(records, 1):
        _keys(record, ("sequence", "previous_sha256", "kind", "data"), code)
        _integer(record["sequence"], code, index, index)
        _hash(record["previous_sha256"], code)
        _need(record["previous_sha256"] == _sha(lines[index - 1]), code)
        kind, data = record["kind"], record["data"]
        _need(type(kind) is str, code)
        if kind == "reserve":
            _keys(data, ("permit", "evidence_path", "reserved_at_utc"), code)
            permit = data["permit"]
            _permit(permit)
            _path(data["evidence_path"], code)
            _utc(data["reserved_at_utc"], code)
            _need(permit["run_id"] not in reserved
                  and permit["permit_id"] not in permits, code)
            if permit["mode"] == "recover-migration":
                _need(permit["failed_run_id"] in reserved, code)
            reserved[permit["run_id"]] = data
            permits.add(permit["permit_id"])
        elif kind in ("intent", "complete"):
            _keys(data, ("run_id", "operation", "at_utc"), code)
            _uuid(data["run_id"], code)
            _need(data["run_id"] in reserved, code)
            _id(data["operation"], code, 64)
            _utc(data["at_utc"], code)
        elif kind == "outcome":
            _keys(data, ("run_id", "code", "outcome", "evidence_path", "evidence_sha256"), code)
            _uuid(data["run_id"], code)
            _need(data["run_id"] in reserved, code)
            if data["code"] is not None:
                _id(data["code"], code)
            _need(data["outcome"] in (
                "inspected", "not-applied", "rolled-back", "partial-applied",
                "committed-unverified", "verified", "unknown"), code)
            _path(data["evidence_path"], code)
            _hash(data["evidence_sha256"], code)
            _need(data["evidence_path"] == reserved[data["run_id"]]["evidence_path"], code)
        elif kind == "recovery-completion":
            _keys(data, (
                "at_utc", "failed_run_id", "recovery_run_id", "verification_run_id",
                "failed_evidence_sha256", "recovery_evidence_sha256",
                "recovery_manifest_sha256", "verification_evidence_sha256"), code)
            _utc(data["at_utc"], code)
            for name, value in data.items():
                if name.endswith("_run_id"):
                    _uuid(value, code)
                    _need(value in reserved, code)
                elif name.endswith("_sha256"):
                    _hash(value, code)
        elif kind == "pre-dispatch-disposition":
            _keys(data, (
                "approval_reference", "at_utc", "classification", "diagnosis_sha256",
                "expected_previous_record_sha256", "failed_evidence_sha256",
                "failed_run_id", "reconciliation_evidence_sha256",
                "reconciliation_run_id"), code)
            _id(data["approval_reference"], code)
            _utc(data["at_utc"], code)
            _need(data["classification"] == "no-business-dispatch", code)
            for name, value in data.items():
                if name.endswith("_sha256"):
                    _hash(value, code)
                elif name.endswith("_run_id"):
                    _uuid(value, code)
                    _need(value in reserved, code)
        else:
            raise _Reject(code)
    write = records[38]
    _need(write["kind"] == "reserve", code)
    write_data = write["data"]
    run = write_data["permit"]["run_id"]
    _need(write_data["permit"]["mode"] == "instances"
          and write_data["permit"]["stage"] == "instances", code)
    _need(sum(r["kind"] == "reserve" and r["data"]["permit"]["mode"] == "instances"
              for r in records) == 1, code)
    previous = None
    operations = ("DemoImportReceipt-0",) + tuple(
        "DemoRecord-" + str(i) for i in range(6)) + ("commit",)
    for offset, operation in enumerate(operations):
        for pair, kind in enumerate(("intent", "complete")):
            entry = records[39 + 2 * offset + pair]
            _need(entry["kind"] == kind and entry["data"]["run_id"] == run
                  and entry["data"]["operation"] == operation, code)
            at = entry["data"]["at_utc"]
            _need(previous is None or previous <= at, code)
            previous = at
    for record in records:
        data, kind = record["data"], record["kind"]
        _need(not (kind == "outcome" and data["run_id"] == run), code)
        if kind in ("recovery-completion", "pre-dispatch-disposition"):
            _need(all(value != run for key, value in data.items()
                      if key.endswith("_run_id")), code)
        if kind == "reserve" and data["permit"]["mode"] == "recover-migration":
            _need(data["permit"]["failed_run_id"] != run, code)
    verification, terminal = records[55], records[56]
    _need(verification["kind"] == "reserve", code)
    vp = verification["data"]["permit"]
    _need(vp["mode"] == "verify" and vp["stage"] == "instances", code)
    _need(terminal["kind"] == "outcome"
          and terminal["data"]["run_id"] == vp["run_id"]
          and terminal["data"]["outcome"] == "not-applied"
          and terminal["data"]["code"] == "readback-mismatch", code)
    return reserved


def _provenance(value):
    code = "provenance-invalid"
    _keys(value, (
        "candidate_baseline_change", "candidate_config_changes",
        "commit_object_raw_sha256", "created_at_utc", "extraction_method", "format",
        "historical_input_sha256", "live_read_not_run", "no_admission_created",
        "no_independent_verification_claimed", "prior_failure",
        "query_fingerprint_method", "reviewed_source_sha256", "reviewed_test_path",
        "reviewed_test_sha256", "runtime_query_set_sha256", "runtime_reader_source_sha256",
        "selected_git_tree_sha256", "source_archive_sha256", "source_archive_size_bytes",
        "source_commit", "source_inventory_entries_sha256", "source_inventory_map_sha256",
        "source_origin", "source_root", "status", "supplied_reviews", "write_hold"), code)
    _need(value["format"] == "offline-corrected-reader-provenance-v1"
          and value["source_commit"] == _REVISION, code)
    for name in (
        "live_read_not_run", "no_admission_created",
        "no_independent_verification_claimed", "write_hold",
    ):
        _need(value[name] is True, code)
    _utc(value["created_at_utc"], code)
    _integer(value["source_archive_size_bytes"], code, 1, 4194304)
    historical = value["historical_input_sha256"]
    _keys(historical, ("accepted_reconciliation", "baseline", "historical_ledger",
                       "population_config", "read_config", "target_anchor"), code)
    for item in historical.values():
        _hash(item, code)
    for name, item in value.items():
        if name.endswith("_sha256") and name != "historical_input_sha256":
            _hash(item, code)
    for name in ("reviewed_test_path", "source_origin", "source_root"):
        _path(value[name], code)
    for name in ("candidate_baseline_change", "extraction_method", "prior_failure",
                 "query_fingerprint_method", "status"):
        _text(value[name], code)
    changes = value["candidate_config_changes"]
    _need(type(changes) is list and len(changes) <= 8, code)
    for change in changes:
        _text(change, code)
    _keys(value["supplied_reviews"], ("contract", "docs", "source_tests"), code)
    for review in value["supplied_reviews"].values():
        _text(review, code)


def _profile(profile, code):
    _keys(profile, ("host", "database", "authority", "scope", "encrypt",
                    "trust_server_certificate", "hostname_validation"), code)
    _id(profile["host"], code, 4096)
    _id(profile["database"], code, 4096)
    _need(profile["authority"] == "https://login.microsoftonline.us"
          and profile["scope"] == "https://database.usgovcloudapi.net/.default"
          and profile["encrypt"] is True
          and profile["hostname_validation"] is True
          and profile["trust_server_certificate"] is False, code)


def _population(config, target, code):
    _keys(config, (
        "profile", "expected_tenant_id", "expected_subscription_id",
        "expected_operator_oid", "expected_sql_principal", "target_evidence_path",
        "target_evidence_sha256", "ledger_path", "ledger_id",
        "ledger_genesis_sha256"), code)
    _profile(config["profile"], code)
    for name in ("expected_tenant_id", "expected_subscription_id",
                 "expected_operator_oid", "ledger_id"):
        _uuid(config[name], code)
    _id(config["expected_sql_principal"], code)
    for name in ("target_evidence_path", "ledger_path"):
        _path(config[name], code)
    for name in ("target_evidence_sha256", "ledger_genesis_sha256"):
        _hash(config[name], code)
    _target(target, code)
    for name in ("profile", "expected_tenant_id", "expected_subscription_id",
                 "expected_operator_oid", "ledger_path", "ledger_id",
                 "ledger_genesis_sha256"):
        _equal(config[name], target[name], code)


def _target(target, code):
    _keys(target, (
        "format", "profile", "display_database", "workspace_name",
        "physical_mapping_verified", "expected_tenant_id", "expected_subscription_id",
        "expected_operator_oid", "ledger_path", "ledger_id", "ledger_genesis_sha256",
        "base_schema_sha256", "database_collation", "schema_change_window",
        "approval_reference"), code)
    _id(target["format"], code)
    _profile(target["profile"], code)
    _need(target["display_database"] == "ontology_catalog"
          and target["workspace_name"] == "ontology"
          and target["physical_mapping_verified"] is True, code)
    for name in ("expected_tenant_id", "expected_subscription_id",
                 "expected_operator_oid", "ledger_id"):
        _uuid(target[name], code)
    _path(target["ledger_path"], code)
    _hash(target["ledger_genesis_sha256"], code)
    _hash(target["base_schema_sha256"], code)
    _id(target["database_collation"], code)
    _id(target["approval_reference"], code)
    window = target["schema_change_window"]
    _keys(window, ("not_before_utc", "expires_utc", "reference"), code)
    _id(window["reference"], code)
    _interval(window, code)


def _identity(rows, code, extended=False):
    _need(type(rows) is list and len(rows) == 1, code)
    row = rows[0]
    columns = ("database_name", "principal_name", "view_definition",
               "database_collation", "schema_owner")
    _keys(row, columns + (("create_table", "alter_schema") if extended else ()), code)
    for name in ("database_name", "principal_name", "database_collation", "schema_owner"):
        _text(row[name], code)
    _integer(row["view_definition"], code, 1, 1)
    _need(row["schema_owner"] == "dbo", code)
    if extended:
        _integer(row["create_table"], code)
        _integer(row["alter_schema"], code)


def _metadata(value, code):
    _keys(value, _METADATA, code)
    for query, columns in _METADATA.items():
        rows = value[query]
        _need(type(rows) is list and len(rows) <= 512, code)
        for row in rows:
            _keys(row, (name for name, _ in columns), code)
            for name, cls in columns:
                item = row[name]
                _need((item is None and (query, name) in _NULLABLE)
                      or type(item) is cls, code)
    _equal(value["Q4"], [], code)
    _need(len(value["Q2"]) == 1, code)
    _integer(value["Q2"][0]["exact_name"], code, 1, 1)
    _equal(value["Q12a"], [{"explicit_permission_count": 0}], code)
    children = value["Q12b"]
    previous = None
    object_ids = set()
    # Q12b is database-wide.  Neither parent=0 nor a parent outside Q5 is an
    # error; preserve the complete retained array and padded Q5 text verbatim.
    for row in children:
        _integer(row["object_id"], code, 1, 2147483647)
        _integer(row["parent_id"], code, 0, 2147483647)
        _integer(row["internal_type"], code, 0, 255)
        order = (row["parent_id"], row["internal_type"], row["object_id"])
        _need(row["object_id"] not in object_ids
              and (previous is None or previous < order), code)
        object_ids.add(row["object_id"])
        previous = order


def _schema(value, code):
    _need(type(value) is list and len(value) == 33, code)
    names = []
    for entry in value:
        _need(type(entry) is list and len(entry) == 6, code)
        _need(type(entry[0]) is str
              and all(type(part) is list for part in entry[1:]), code)
        names.append(entry[0])
    _equal(names, sorted(("ontology_i2." + t for t in _TABLES),
                         key=lambda text: text.encode("utf-8")), code)


def _scalar(value):
    return value is None or type(value) in (str, int, bool)


def _sessions(value, code):
    _need(type(value) is list and 1 <= len(value) <= 4, code)
    for session in value:
        _need(type(session) is list and len(session) <= 256, code)
        for trace in session:
            _need(type(trace) is dict, code)
            if trace.keys() == {"driver_name", "driver_version", "autocommit"}:
                _text(trace["driver_name"], code)
                _text(trace["driver_version"], code)
                _need(type(trace["autocommit"]) is bool, code)
                continue
            kind = trace.get("kind")
            _need(kind in ("execute", "query"), code)
            names = ("kind", "sql_sha256", "started_at_utc", "completed_at_utc")
            _keys(trace, names + (("columns", "rows") if kind == "query" else ()), code)
            _hash(trace["sql_sha256"], code)
            _utc(trace["started_at_utc"], code)
            _utc(trace["completed_at_utc"], code)
            if kind == "query":
                columns, rows = trace["columns"], trace["rows"]
                _need(type(columns) is list and len(columns) <= 32
                      and all(type(c) is str for c in columns), code)
                _need(len(set(columns)) == len(columns), code)
                _need(type(rows) is list and len(rows) <= 512, code)
                for row in rows:
                    _keys(row, columns, code)
                    _need(all(_scalar(item) for item in row.values()), code)


def _manifest(raw, parser, code):
    value = parser.decode(raw)
    _need(type(value) is dict, code)
    return value


def _document(role):
    """The closed six-document contract; no fixture or source loading."""
    supplier, part, program, supplies, requires, evidence = _ROLES
    keys = {
        supplier: (("supplier-id", "DEMO-SUP-001"),),
        part: (("part-number", "DEMO-PART-001"),),
        program: (("program-id", "DEMO-PROG-001"),),
        supplies: (("source.supplier-id", "DEMO-SUP-001"),
                   ("target.part-number", "DEMO-PART-001")),
        requires: (("source.program-id", "DEMO-PROG-001"),
                   ("target.part-number", "DEMO-PART-001")),
        evidence: (("object-schema", "dbo"), ("object-name", "qm_gold_exposure_evidence"),
                   ("bom-id", "DEMO-BOM-001")),
    }
    payloads = {
        supplier: {"supplier-id": "DEMO-SUP-001"},
        part: {"part-number": "DEMO-PART-001", "sole-source": True},
        program: {"program-id": "DEMO-PROG-001"},
        supplies: {},
        requires: {"bom-id": "DEMO-BOM-001", "bom-quantity": 2},
        evidence: {
            "supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001",
            "program-id": "DEMO-PROG-001", "sole-source": True,
            "bom-id": "DEMO-BOM-001", "bom-quantity": 2, "as-of-date": _DATE,
            "dataset-version": "quartermaster-starter-v1",
            "calculation-version": "direct-dependency-v1", "is-synthetic": True,
            "schedule-impact-calculated": False, "object-schema": "dbo",
            "object-name": "qm_gold_exposure_evidence",
        },
    }
    relationship = role in (supplies, requires)
    return {
        "mode": "i2-draft-demo", "is_synthetic": True, "record_id": role,
        "kind": "evidence" if role == evidence else (
            "relationship" if relationship else "entity"),
        "definition_id": None if role == evidence else role,
        "evidence_kind": evidence if role == evidence else None,
        "source_id": _SOURCE, "as_of_date": _DATE,
        "key": [[name, "string", value] for name, value in keys[role]],
        "payload": payloads[role],
        "endpoints": [
            {"direction": "source", "record_id": supplier if role == supplies else program},
            {"direction": "target", "record_id": part},
        ] if relationship else [],
        "input_links": [{"role": r, "record_id": r} for r in _ROLES[:5]]
        if role == evidence else [],
    }


def _blob(row, name, cap, parser, code, canonical=False):
    raw = _hex(row[name + "_bytes"], cap, code)
    _need(bool(raw), code)
    _need(_sha(raw) == row[name + "_sha256"], code)
    value = parser.decode(raw)
    if canonical:
        _need(_canonical(value) == raw, code)
    return value, raw


def _rows(tables, manifests, parser, code):
    _keys(tables, _DEMOS, code)
    for table, count in zip(_DEMOS, _COUNTS):
        rows = tables[table]
        _need(type(rows) is list and len(rows) == count, code)
        for row in rows:
            _keys(row, _COLUMNS[table], code)
            for name, value in row.items():
                if name.endswith("_sha256"):
                    _hash(value, code)
                elif name in ("run_id", "import_id"):
                    _uuid(value, code)
                elif name in ("installed_at_utc", "recorded_at_utc"):
                    _utc(value, code)
                elif name == "row_count":
                    _integer(value, code)
                elif name in ("definition_id", "evidence_kind") and value is None:
                    pass
                else:
                    _need(type(value) is str, code)
            if "operator_reference" in row:
                _id(row["operator_reference"], code)
        pk = _PRIMARY[table]
        _need(len({_canonical([row[k] for k in pk]) for row in rows}) == count, code)
    extension = tables["DemoExtension"][0]
    catalog = tables["DemoCatalog"][0]
    receipts = {r["checkpoint"]: r for r in tables["DemoImportReceipt"]}
    _need(receipts.keys() == {"definitions", "instances"}, code)
    definitions, instances = receipts["definitions"], receipts["instances"]
    _need(extension["extension_id"] == _EXTENSION, code)
    _need(len({extension["run_id"], definitions["run_id"], instances["run_id"]}) == 3, code)
    _need(definitions["import_id"] != instances["import_id"], code)
    _need(extension["installed_at_utc"] <= definitions["recorded_at_utc"]
          <= instances["recorded_at_utc"], code)
    _need(catalog["catalog_id"] == _CATALOG and catalog["catalog_version"] == _VERSION
          and catalog["status"] == "draft"
          and catalog["import_id"] == definitions["import_id"], code)
    raw_document, _ = _blob(catalog, "raw", 65536, parser, code)
    canonical_document, canonical_bytes = _blob(
        catalog, "canonical", 65536, parser, code, True)
    _equal(raw_document, canonical_document, code)
    _need(type(raw_document) is dict
          and type(raw_document.get("governance")) is dict, code)
    _need(raw_document.get("catalog_id") == catalog["catalog_id"]
          and raw_document.get("catalog_version") == catalog["catalog_version"]
          and raw_document["governance"].get("status") == "draft", code)
    _need(_canonical(raw_document) == canonical_bytes, code)
    for checkpoint, receipt in receipts.items():
        _need(receipt["extension_id"] == _EXTENSION, code)
        _integer(receipt["row_count"], code, 1 if checkpoint == "definitions" else 6,
                 1 if checkpoint == "definitions" else 6)
        raw = _hex(receipt["manifest_bytes"], 131072, code)
        _need(raw == manifests[checkpoint][0]
              and _sha(raw) == receipt["manifest_sha256"], code)
        manifest = _manifest(raw, parser, code)
        for key in ("payload_sha256", "catalog_sha256"):
            _need(key in manifest, code)
            _hash(manifest[key], code)
            _need(manifest[key] == receipt[key], code)
        _need(receipt["catalog_sha256"] == catalog["canonical_sha256"], code)
    _need(definitions["payload_sha256"] == catalog["canonical_sha256"], code)
    _need(extension["manifest_sha256"] == _sha(manifests["migration"][0]), code)
    documents, by_role = {}, {}
    for row in tables["DemoRecord"]:
        role = row["record_id"]
        _need(role in _ROLES and role not in by_role, code)
        _need(row["catalog_id"] == _CATALOG and row["catalog_version"] == _VERSION
              and row["import_id"] == instances["import_id"]
              and row["source_id"] == _SOURCE and row["as_of_date"] == _DATE, code)
        document, _ = _blob(row, "record", 8192, parser, code, True)
        key, _ = _blob(row, "key", 2048, parser, code, True)
        expected = _document(role)
        _equal(document, expected, code)
        _equal(key, document["key"], code)
        _need(row["record_kind"] == document["kind"]
              and row["definition_id"] == document["definition_id"]
              and row["evidence_kind"] == document["evidence_kind"], code)
        documents[role], by_role[role] = document, row
    _need(_sha(_canonical([documents[r] for r in _ROLES]))
          == instances["payload_sha256"], code)
    return extension, catalog, receipts, documents, by_role


def _reconciliation(value, parser):
    code = "reconciliation-invalid"
    _keys(value, (
        "acknowledged_ddl", "code", "completed_at_utc", "config", "format",
        "identity_checked_at_utc", "manifests", "observations", "outcome",
        "permit", "sessions", "started_at_utc", "target"), code)
    _need(value["format"] == "i2-draft-demo-evidence-v1"
          and value["code"] == "readback-mismatch" and value["outcome"] == "not-applied", code)
    _integer(value["acknowledged_ddl"], code, 0, 0)
    for key in ("completed_at_utc", "identity_checked_at_utc", "started_at_utc"):
        _utc(value[key], code)
    _population(value["config"], value["target"], code)
    # The retained permit schema is the same finite ledger schema.  Reclassify
    # its shape failure here, without invoking operational permit admission.
    try:
        _permit(value["permit"])
    except _Reject:
        raise _Reject(code) from None
    observations = value["observations"]
    _need(type(observations) is list and len(observations) == 1, code)
    observation = observations[0]
    _keys(observation, ("identity", "metadata", "observed_at_utc", "schema", "tables"), code)
    identity = observation["identity"]
    _identity([identity], code, True)
    _utc(observation["observed_at_utc"], code)
    _metadata(observation["metadata"], code)
    _schema(observation["schema"], code)
    _keys(observation["tables"], _TABLES, code)
    for table in _ORIGINALS:
        _equal(observation["tables"][table], [], code)
    _keys(value["manifests"], ("migration", "definitions", "instances"), code)
    manifests = {}
    for key, item in value["manifests"].items():
        raw = _hex(item, 131072, code)
        manifests[key] = (raw, _manifest(raw, parser, code))
    _sessions(value["sessions"], code)
    demos = {t: observation["tables"][t] for t in _DEMOS}
    decoded = _rows(demos, manifests, parser, code)
    return observation, manifests, decoded


def _pass(value, manifests, parser):
    code = "read-invalid"
    _keys(value, _PASS_KEYS, code)
    _need(len(_canonical(value)) <= 524288, "bounds-exceeded")
    _identity(value["identity"], code)
    _metadata({key: value[key] for key in _METADATA}, code)
    for table in _TABLES:
        _equal(value["permission:" + table], [{"can_select": 1}], code)
    for table in _ORIGINALS:
        _equal(value["Q13:" + table], [{"has_rows": 0}], code)
    for table, count in zip(_DEMOS, _COUNTS):
        _equal(value["count:" + table], [{"row_count": count}], code)
    tables = {t: value["rows:" + t] for t in _DEMOS}
    decoded = _rows(tables, manifests, parser, code)
    return tables, decoded


def _read_projection_shape(dependency, provenance):
    code = "read-invalid"
    _keys(dependency, (
        "supplier_id", "part_number", "program_id", "bom_id",
        "bom_quantity", "sole_source", "as_of_date"), code)
    for key in ("supplier_id", "part_number", "program_id", "bom_id", "as_of_date"):
        _id(dependency[key], code)
    _integer(dependency["bom_quantity"], code, 2, 2)
    _need(dependency["sole_source"] is True, code)
    _keys(provenance, (
        "extension_id", "catalog_id", "catalog_version", "catalog_status", "source_id",
        "catalog_raw_sha256", "catalog_canonical_sha256", "schema_sha256",
        "validator_sha256", "receipts", "records", "endpoint_links",
        "evidence_input_links", "dataset_version", "calculation_version",
        "projection_sha256", "demo_rows_sha256", "baseline_sha256"), code)
    for name in (
        "extension_id", "catalog_id", "catalog_version", "catalog_status",
        "source_id", "dataset_version", "calculation_version",
    ):
        _id(provenance[name], code)
    for name in (
        "catalog_raw_sha256", "catalog_canonical_sha256", "schema_sha256",
        "validator_sha256", "projection_sha256", "demo_rows_sha256", "baseline_sha256",
    ):
        _hash(provenance[name], code)
    _integer(provenance["endpoint_links"], code, 4, 4)
    _integer(provenance["evidence_input_links"], code, 5, 5)
    receipts, records = provenance["receipts"], provenance["records"]
    _need(type(receipts) is list and len(receipts) == 2, code)
    for row, checkpoint, count in zip(
        receipts, ("definitions", "instances"), (1, 6), strict=True,
    ):
        _keys(row, ("checkpoint", "import_id", "run_id", "recorded_at_utc",
                    "manifest_sha256", "payload_sha256", "catalog_sha256", "row_count"), code)
        _need(row["checkpoint"] == checkpoint, code)
        _uuid(row["import_id"], code)
        _uuid(row["run_id"], code)
        _utc(row["recorded_at_utc"], code)
        for name in ("manifest_sha256", "payload_sha256", "catalog_sha256"):
            _hash(row[name], code)
        _integer(row["row_count"], code, count, count)
    _need(type(records) is list and len(records) == 6, code)
    for row, role in zip(records, _ROLES, strict=True):
        _keys(row, ("record_id", "key_sha256", "record_sha256"), code)
        _need(row["record_id"] == role, code)
        _hash(row["key_sha256"], code)
        _hash(row["record_sha256"], code)


def _read_claim_comparisons(value):
    """Retained context comparisons only, never token authentication."""
    code = "read-invalid"
    comparisons = value["identity_comparisons"]
    _keys(comparisons, (
        "audience", "cloud", "issuer", "operator_oid", "subscription_id", "tenant_id",
        "claim_inspection_not_signature_verification", "human_account", "matched",
        "expires_epoch", "not_before_epoch"), code)
    for name in (
        "claim_inspection_not_signature_verification", "human_account", "matched",
    ):
        _need(comparisons[name] is True, code)
    _need(comparisons["cloud"] == "AzureUSGovernment"
          and comparisons["audience"] in (
              "https://database.usgovcloudapi.net/",
              "https://database.usgovcloudapi.net"), code)
    for claim, expected in (
        ("tenant_id", "expected_tenant_id"),
        ("subscription_id", "expected_subscription_id"),
        ("operator_oid", "expected_operator_oid"),
    ):
        _uuid(comparisons[claim], code)
        _need(comparisons[claim] == value["expected_identity"][expected], code)
    _need(comparisons["operator_oid"] == value["admission"]["expected_operator_oid"], code)
    tenant = comparisons["tenant_id"]
    _need(comparisons["issuer"] in (
        "https://sts.windows.net/" + tenant + "/",
        "https://login.microsoftonline.us/" + tenant + "/v2.0"), code)
    _integer(comparisons["not_before_epoch"], code, 0, 253402300799)
    _integer(comparisons["expires_epoch"], code, 0, 253402300799)
    _need(comparisons["not_before_epoch"] < comparisons["expires_epoch"], code)
    # Integer timedelta arithmetic preserves fractional seconds in the other
    # observations, without local timezone, platform timestamp or clock access.
    epoch = datetime(1970, 1, 1)
    not_before = epoch + timedelta(seconds=comparisons["not_before_epoch"])
    expires = epoch + timedelta(seconds=comparisons["expires_epoch"])
    _need(not_before <= _utc(value["dispatches"][1]["started_at_utc"], code)
          and expires > _utc(value["completed_at_utc"], code), code)


def _read_trace(value):
    code = "read-invalid"
    trace = value["trace"]
    _need(type(trace) is list and len(trace) == 183, code)
    previous_start = previous_end = value["started_at_utc"]
    idle = [{
        "transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
        "implicit_transactions": 0, "isolation_level": 4,
    }]
    active = [{**idle[0], "transaction_count": 1, "transaction_state": 1}]
    for index, entry in enumerate(trace):
        _keys(entry, (
            "operation", "sql_sha256", "started_at_utc", "completed_at_utc",
            "count", "rows_sha256"), code)
        _id(entry["operation"], code)
        _hash(entry["sql_sha256"], code)
        _hash(entry["rows_sha256"], code)
        _integer(entry["count"], code, 0, 512)
        dispatch = value["dispatches"][index + 2]
        _need(entry["operation"] == dispatch["operation"]
              and entry["sql_sha256"] == dispatch["sql_sha256"], code)
        _utc(entry["started_at_utc"], code)
        _utc(entry["completed_at_utc"], code)
        _need(value["started_at_utc"] <= entry["started_at_utc"]
              <= entry["completed_at_utc"] <= value["completed_at_utc"]
              and previous_start <= entry["started_at_utc"]
              and previous_end <= entry["completed_at_utc"], code)
        previous_start, previous_end = entry["started_at_utc"], entry["completed_at_utc"]
        if 13 <= index <= 180:
            pass_number = (index - 13) // 84
            rows = value["passes"][pass_number][entry["operation"]]
        elif index in (10, 182):
            rows = idle
        elif index == 12:
            rows = active
        else:
            # Nine setup statements, isolation, begin, rollback: no rows.
            rows = []
        _integer(entry["count"], code, len(rows), len(rows))
        _need(entry["rows_sha256"] == _sha(_canonical(rows)), code)
    # No timestamp equality or cross-stream before/after constraint is valid.
    # Both streams independently lie inside the already validated read window.


def _read(value, manifests, parser):
    code = "read-invalid"
    _keys(value, (
        "admission", "baseline", "begin_possible", "cleanup_code", "closed", "code",
        "completed_at_utc", "dependency", "dispatches", "expected_identity", "format",
        "historical_ledger_after_sha256", "historical_ledger_before_sha256",
        "identity_comparisons", "input_hashes", "limitations", "passes", "provenance",
        "rollback_confirmed", "run_id", "started_at_utc", "target", "trace",
        "validation", "worker_dead",
        "worker_exitcode"), code)
    _need(value["format"] == "i2-demo-read-evidence-v1"
          and value["validation"] == "matched-current-state-only"
          and value["code"] is None and value["cleanup_code"] is None, code)
    for name in ("begin_possible", "closed", "rollback_confirmed", "worker_dead"):
        _need(value[name] is True, code)
    _integer(value["worker_exitcode"], code, 0, 0)
    _uuid(value["run_id"], code)
    _utc(value["started_at_utc"], code)
    _utc(value["completed_at_utc"], code)
    _need(value["started_at_utc"] <= value["completed_at_utc"], code)
    for name in ("historical_ledger_after_sha256", "historical_ledger_before_sha256"):
        _hash(value[name], code)
    _equal(value["limitations"], list(_READ_LIMITATIONS), code)
    _need(type(value["input_hashes"]) is dict and len(value["input_hashes"]) == 6, code)
    for path, digest in value["input_hashes"].items():
        _path(path, code)
        _hash(digest, code)
    _keys(value["expected_identity"], (
        "expected_tenant_id", "expected_subscription_id",
        "expected_operator_oid", "expected_sql_principal"), code)
    for name in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid"):
        _uuid(value["expected_identity"][name], code)
    _id(value["expected_identity"]["expected_sql_principal"], code)
    _target(value["target"], code)
    _read_projection_shape(value["dependency"], value["provenance"])
    # Embedded context snapshots must themselves be structurally valid before
    # their exact equality with the separately supplied originals is checked.
    _baseline(value["baseline"], code)
    _admission(value["admission"], code)
    _need(value["admission"]["not_before_utc"] <= value["started_at_utc"]
          <= value["completed_at_utc"] <= value["admission"]["expires_utc"], code)
    _need(value["run_id"] == value["admission"]["run_id"], code)
    passes = value["passes"]
    _need(type(passes) is list and len(passes) == 2, code)
    first = _pass(passes[0], manifests, parser)
    _pass(passes[1], manifests, parser)
    _equal(passes[0], passes[1], code)
    dispatches = value["dispatches"]
    operations = (
        ("identity", "connect") + tuple("setup:" + str(i) for i in range(1, 10))
        + ("isolation", "state", "begin", "state")
        + _PASS_KEYS + _PASS_KEYS + ("rollback", "state")
    )
    _need(type(dispatches) is list and len(dispatches) == 185, code)
    previous = value["started_at_utc"]
    for entry, operation in zip(dispatches, operations, strict=True):
        _keys(entry, ("operation", "sql_sha256", "started_at_utc", "maximum_seconds"), code)
        _id(entry["operation"], code)
        _need(entry["operation"] == operation, code)
        if operation == "connect":
            _need(entry["sql_sha256"] is None, code)
        else:
            _hash(entry["sql_sha256"], code)
        budget = 45 if operation == "identity" and entry is dispatches[0] else (
            25 if operation == "connect" else 15)
        _integer(entry["maximum_seconds"], code, budget, budget)
        _utc(entry["started_at_utc"], code)
        _need(previous <= entry["started_at_utc"] <= value["completed_at_utc"], code)
        previous = entry["started_at_utc"]
    _read_claim_comparisons(value)
    _read_trace(value)
    return first


def _q12b_sql_selector(read):
    """Extract only a safe Q-trace selector; defer all R failures to R's stage."""
    if type(read) is not dict:
        return None
    dispatches = read.get("dispatches")
    if type(dispatches) is not list or len(dispatches) != 185:
        return None
    offset = _PASS_KEYS.index("Q12b")
    hashes = []
    for index in (15 + offset, 99 + offset):
        entry = dispatches[index]
        if type(entry) is not dict or entry.get("operation") != "Q12b":
            return None
        digest = entry.get("sql_sha256")
        if type(digest) is not str or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            return None
        hashes.append(digest)
    if hashes[0] != hashes[1]:
        return None
    return hashes[0]


def _q12b_query_trace(reconciliation, sql_hash, observation):
    """Validate Q's own retained query trace before general cross-bindings."""
    matching = [
        trace for session in reconciliation["sessions"] for trace in session
        if trace.get("kind") == "query" and trace["sql_sha256"] == sql_hash
    ]
    code = "reconciliation-invalid"
    _need(len(matching) == 1, code)
    trace = matching[0]
    _equal(trace["columns"], ["object_id", "parent_id", "internal_type"], code)
    _equal(trace["rows"], observation["metadata"]["Q12b"], code)
    _need(reconciliation["started_at_utc"] <= trace["started_at_utc"]
          <= trace["completed_at_utc"] <= reconciliation["completed_at_utc"], code)


def _sorted_rows(table, rows):
    return sorted(rows, key=lambda row: _canonical([row[k] for k in _PRIMARY[table]]))


def _projection(tables, schema):
    roles = {r["import_id"]: r["checkpoint"] for r in tables["DemoImportReceipt"]}
    projected = {}
    for table in _DEMOS:
        rows = []
        for row in tables[table]:
            copy = dict(row)
            if table == "DemoExtension":
                del copy["run_id"]
                del copy["installed_at_utc"]
            elif table == "DemoImportReceipt":
                del copy["run_id"]
                del copy["recorded_at_utc"]
            if "import_id" in copy:
                copy["import_id"] = roles[copy["import_id"]]
            rows.append(copy)
        projected[table] = _sorted_rows(table, rows)
    return {
        "format": "i2-draft-demo-state-v1", "schema": schema,
        "tables": [
            {"name": "ontology_i2." + table,
             "count": len(projected[table]) if table in projected else 0,
             "rows": projected.get(table, [])}
            for table in sorted(_TABLES, key=lambda t: ("ontology_i2." + t).encode("utf-8"))
        ],
    }


def _derived(decoded, tables, baseline, baseline_hash):
    extension, catalog, receipts, documents, records = decoded
    evidence = documents["direct-dependency"]["payload"]
    dependency = {
        "supplier_id": documents["supplier"]["payload"]["supplier-id"],
        "part_number": documents["part"]["payload"]["part-number"],
        "program_id": documents["program"]["payload"]["program-id"],
        "bom_id": documents["requires"]["payload"]["bom-id"],
        "bom_quantity": documents["requires"]["payload"]["bom-quantity"],
        "sole_source": documents["part"]["payload"]["sole-source"],
        "as_of_date": documents["requires"]["as_of_date"],
    }
    provenance = {
        "extension_id": extension["extension_id"],
        "catalog_id": catalog["catalog_id"], "catalog_version": catalog["catalog_version"],
        "catalog_status": catalog["status"], "source_id": documents["supplier"]["source_id"],
        "catalog_raw_sha256": catalog["raw_sha256"],
        "catalog_canonical_sha256": catalog["canonical_sha256"],
        "schema_sha256": catalog["schema_sha256"],
        "validator_sha256": catalog["validator_sha256"],
        "receipts": [{key: receipts[checkpoint][key] for key in (
            "checkpoint", "import_id", "run_id", "recorded_at_utc", "manifest_sha256",
            "payload_sha256", "catalog_sha256", "row_count")}
            for checkpoint in ("definitions", "instances")],
        "records": [{key: records[role][key] for key in (
            "record_id", "key_sha256", "record_sha256")} for role in _ROLES],
        "endpoint_links": sum(len(doc["endpoints"]) for doc in documents.values()),
        "evidence_input_links": sum(len(doc["input_links"]) for doc in documents.values()),
        "dataset_version": evidence["dataset-version"],
        "calculation_version": evidence["calculation-version"],
        "projection_sha256": baseline["projection_sha256"],
        "demo_rows_sha256": _sha(_canonical(tables)),
        "baseline_sha256": baseline_hash,
    }
    return dependency, provenance


def _bindings(inputs, raw, ledger, lines, reserved, config, baseline, admission,
              provenance, reconciliation, read, q_parts, r_parts):
    code = "binding-mismatch"
    refs = (
        inputs.historical_ledger, inputs.instances_proof, inputs.accepted_read,
        inputs.reconciliation, inputs.read_config, inputs.baseline,
        inputs.admission, inputs.reader_provenance,
    )
    lref, pref, _rref, qref, cref, bref, aref, _vref = refs
    exp = inputs.expectations
    _equal(config["baseline"], {"path": bref.path, "sha256": bref.sha256})
    _need(admission["config_sha256"] == cref.sha256
          and admission["baseline_sha256"] == bref.sha256, code)
    _equal(read["admission"], admission)
    _equal(read["baseline"], baseline)
    _equal(baseline["reconciliation"], {"path": qref.path, "sha256": qref.sha256})
    _need(baseline["reconciliation_review_reference"] == exp.reconciliation_review_reference
          and admission["approval_reference"] == exp.read_approval_reference, code)
    genesis = ledger[0]
    _equal(baseline["historical_ledger"], {
        "path": lref.path, "ledger_id": genesis["ledger_id"],
        "genesis_sha256": _sha(lines[0]), "size_bytes": len(raw[0]),
        "file_sha256": lref.sha256,
    })
    _need(read["historical_ledger_before_sha256"]
          == read["historical_ledger_after_sha256"] == lref.sha256, code)
    population, target = reconciliation["config"], reconciliation["target"]
    expected_hashes = [
        (cref.path, cref.sha256), (bref.path, bref.sha256),
        (qref.path, qref.sha256), (aref.path, aref.sha256),
        (config["population_config"]["path"], config["population_config"]["sha256"]),
        (population["target_evidence_path"], population["target_evidence_sha256"]),
    ]
    _need(len({p for p, _ in expected_hashes}) == 6, code)
    _equal(read["input_hashes"], dict(expected_hashes))
    _need(config["population_config"]["sha256"] == baseline["population_config_sha256"]
          and population["target_evidence_sha256"] == baseline["target_evidence_sha256"], code)
    _equal(read["target"], target)
    _equal(read["expected_identity"], {key: population[key] for key in (
        "expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
        "expected_sql_principal")})
    _need(admission["expected_operator_oid"] == population["expected_operator_oid"], code)
    for claim, expected in (
        ("tenant_id", "expected_tenant_id"),
        ("subscription_id", "expected_subscription_id"),
        ("operator_oid", "expected_operator_oid"),
    ):
        _need(read["identity_comparisons"][claim] == population[expected], code)
    _need(population["ledger_path"] == lref.path
          and population["ledger_id"] == genesis["ledger_id"]
          and population["ledger_genesis_sha256"] == _sha(lines[0])
          and genesis["profile_sha256"] == _sha(_canonical(population["profile"])), code)
    for data in reserved.values():
        permit = data["permit"]
        for key, expected in (
            ("config_sha256", baseline["population_config_sha256"]),
            ("expected_operator_oid", population["expected_operator_oid"]),
            ("target_evidence_sha256", baseline["target_evidence_sha256"]),
            ("ledger_id", genesis["ledger_id"]),
            ("ledger_genesis_sha256", _sha(lines[0])),
        ):
            _need(permit[key] == expected, code)
    records = ledger[1:]
    _need(records[38]["data"]["evidence_path"] == pref.path, code)
    _equal(reconciliation["permit"], records[55]["data"]["permit"])
    _need(records[55]["data"]["evidence_path"] == qref.path
          and records[56]["data"]["evidence_sha256"] == qref.sha256, code)
    historical = provenance["historical_input_sha256"]
    _need(exp.historical_read_config_sha256 != cref.sha256, code)
    _equal(historical, {
        "accepted_reconciliation": qref.sha256, "baseline": bref.sha256,
        "historical_ledger": lref.sha256,
        "population_config": baseline["population_config_sha256"],
        "read_config": exp.historical_read_config_sha256,
        "target_anchor": baseline["target_evidence_sha256"],
    })
    _need(provenance["runtime_query_set_sha256"] == admission["query_set_sha256"]
          and provenance["runtime_reader_source_sha256"] == admission["reader_source_sha256"],
          code)
    observation, _manifests, q_decoded = q_parts
    for captured in read["passes"]:
        _equal(observation["metadata"]["Q12b"], captured["Q12b"])
    r_tables, r_decoded = r_parts
    q_tables = {t: observation["tables"][t] for t in _DEMOS}
    _need(_sha(_canonical(observation["schema"])) == baseline["schema_sha256"], code)
    for identity in (observation["identity"], read["passes"][0]["identity"][0],
                     read["passes"][1]["identity"][0]):
        _need(identity["database_name"] == population["profile"]["database"]
              and identity["principal_name"] == population["expected_sql_principal"]
              and identity["database_collation"] == target["database_collation"], code)
    for tables, decoded in ((q_tables, q_decoded), (r_tables, r_decoded)):
        _need(_sha(_canonical(_projection(tables, observation["schema"])))
              == baseline["projection_sha256"], code)
        instance = decoded[2]["instances"]
        permit = records[38]["data"]["permit"]
        _need(instance["run_id"] == permit["run_id"]
              and instance["import_id"] == permit["import_id"], code)
        _need(decoded[0]["base_schema_sha256"] == target["base_schema_sha256"], code)
    for table in _DEMOS:
        _equal(_sorted_rows(table, q_tables[table]), _sorted_rows(table, r_tables[table]))
    _need(_sha(_canonical(r_tables)) == baseline["demo_rows_sha256"], code)
    dependency, derived_provenance = _derived(
        r_decoded, r_tables, baseline, bref.sha256)
    _equal(read["dependency"], dependency)
    _equal(read["provenance"], derived_provenance)


def _result(code):
    favorable = code == "hold-unresolved"
    return InstancesAssessment(
        format="i2-demo-instances-assessment-v1",
        outcome="current-state-corroborated-hold-unresolved" if favorable else "rejected",
        code=code, write_hold=True, authoritative=False,
        history=HistoricalGap(55, 0, False, "unproven") if favorable else None,
        current=CurrentSummary((1, 2, 1, 6), "draft", 2, _DATE, True, 0)
        if favorable else None,
        limitations=_LIMITATIONS,
    )


def assess_instances(*, inputs: AssessmentInputs) -> InstancesAssessment:
    """Inspect eight explicit originals; return only redacted unresolved HOLD.

    No clock, operational admission, persistence, execution or embedded-path
    traversal occurs.  Even a favorable return is non-authoritative.
    """
    custody = None
    code = "assessment-failed"
    try:
        try:
            refs = _request(inputs)
        except AttributeError:
            raise _Reject("request-invalid") from None
        _need(sys.platform.startswith("linux") and all(hasattr(os, name) for name in (
            "O_RDONLY", "O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK",
            "geteuid")), "custody-invalid")
        custody = _Custody()
        parser = _Parser()
        raw, values, lines = [], [], None
        for index, (ref, cap) in enumerate(zip(refs, _CAPS)):
            snapshot = custody.snapshot(ref, cap)
            raw.append(snapshot)
            if index == 0:
                decoded, lines = _ledger_decode(snapshot, parser)
                values.append(decoded)
            elif index == 1:
                _need(snapshot == b"", "artifact-mismatch")
                values.append(None)
            else:
                values.append(parser.decode(snapshot))
        ledger, _, read, reconciliation, config, baseline, admission, provenance = values
        reserved = _ledger(ledger, lines)
        _context(config, baseline, admission)
        _provenance(provenance)
        q_parts = _reconciliation(reconciliation, parser)
        # Inspect only the bounded selector structure/hashes here, without
        # admitting R or raising R errors ahead of Q's independently invalid
        # trace.  Missing/malformed selectors remain failures in R's stage.
        q12b_sql = _q12b_sql_selector(read)
        if q12b_sql is not None:
            _q12b_query_trace(reconciliation, q12b_sql, q_parts[0])
        r_parts = _read(read, q_parts[1], parser)
        _need(q12b_sql is not None, "read-invalid")
        _bindings(inputs, raw, ledger, lines, reserved, config, baseline, admission,
                  provenance, reconciliation, read, q_parts, r_parts)
        custody.stable()
        code = "hold-unresolved"
    except _Reject as rejected:
        code = rejected.code
    except (KeyboardInterrupt, SystemExit):
        code = "cancelled"
    except Exception:  # noqa: BLE001 - contract requires fixed, redacted failure
        code = "assessment-failed"
    finally:
        if custody is not None:
            try:
                custody.close()
                if custody.cancelled:
                    code = "cancelled"
                elif custody.close_failed and code == "hold-unresolved":
                    code = "custody-invalid"
            except (KeyboardInterrupt, SystemExit):
                code = "cancelled"
                try:
                    custody.close()
                except (KeyboardInterrupt, SystemExit, Exception):  # noqa: BLE001
                    # Preserve cancellation; never expose cleanup diagnostics.
                    code = "cancelled"
            except Exception:  # noqa: BLE001 - close failures are fixed/redacted
                if code == "hold-unresolved":
                    code = "custody-invalid"
    return _result(code)
