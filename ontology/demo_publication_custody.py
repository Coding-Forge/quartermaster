"""Parent-owned read-only historical exclusion and non-replenishing phase slots.

No initializer, replacement ledger, approval writer or retry exists.
All SQL/identity operations are delegated to the supervised process boundary.
"""

import fcntl
import os
import stat
import time
from datetime import timedelta
from pathlib import Path

from demo_publication import (
    ACCEPTED_READ_SHA256,
    CAVEATS,
    MANIFEST_PATH,
    MODES,
    NEW_COLUMNS,
    ORIGINAL_MANIFEST_PATH,
    PHASES,
    POPULATION_SHA256,
    RECOVERY_ANCHORS,
    RECOVERY_SOURCE_PATHS,
    ROOT,
    SOURCE_PATHS,
    SQL_PATH,
    TARGET_SHA256,
    PublicationError,
    PublicationOutcome,
    canonical,
    check,
    check_window,
    decode,
    digest,
    exact,
    failure_code,
    hash_value,
    identifier,
    now,
    sha,
    utc,
    uuid,
)

MIB = 1024 * 1024
CONFIG_FIELDS = ("format population_config baseline accepted_read reader_provenance "
                 "policy custody_directory")
POLICY_FIELDS = (
    "format workflow_id population_config_sha256 target_evidence_sha256 baseline_sha256 "
    "accepted_read_sha256 historical_ledger_sha256 custody_directory custody_device "
    "custody_inode operator_oid owner_person_ref approval_basis scope historical_write_hold "
    "historical_session_closure ordinary_population_admission technical_review_required "
    "human_owner_acceptance_required"
)
HISTORICAL_PERMIT_FIELDS = (
    "format mode workflow_id permit_id run_id config_sha256 policy_sha256 manifest_sha256 "
    "source_set_sha256 query_set_sha256 expected_operator_oid expected_event_count "
    "expected_event_tip_sha256 predecessor_evidence original_publish_permit owner_approval technical_review "
    "not_before_utc expires_utc max_attempts approval_reference"
)
RECOVERY_INSPECTION_PERMIT_FIELDS = HISTORICAL_PERMIT_FIELDS + " install_recovery"
PERMIT_FIELDS = RECOVERY_INSPECTION_PERMIT_FIELDS + " inspection_completion"
INSPECTION_COMPLETION_FIELDS = (
    "format workflow_id install_recovery inspection_permit inspection_permit_id inspection_run_id "
    "inspection_attempt_sha256 inspection_evidence_sha256 attested_by operator_oid transport "
    "cli_exit_code received_at_utc successful_result successful_result_sha256"
)
RECOVERY_FIELDS = (
    "format purpose workflow_id config_sha256 policy_sha256 custody_device custody_inode "
    "install_attempt install_permit failed_install_evidence original_manifest original_sources "
    "original_source_set_sha256 query_set_sha256 original_extension_rows_sha256 "
    "corrected_manifest_sha256 corrected_source_set_sha256 changed_source_paths owner_person_ref "
    "approval_basis review_reference offline_validation"
)
BASELINE_FIELDS = (
    "format population_config_sha256 target_evidence_sha256 reconciliation "
    "reconciliation_review_reference historical_ledger schema_sha256 projection_sha256 "
    "demo_rows_sha256 historical_write_evidence historical_session_closure write_hold"
)
POPULATION_FIELDS = (
    "profile expected_tenant_id expected_subscription_id expected_operator_oid "
    "expected_sql_principal target_evidence_path target_evidence_sha256 ledger_path "
    "ledger_id ledger_genesis_sha256"
)
TARGET_FIELDS = (
    "format profile display_database workspace_name physical_mapping_verified "
    "expected_tenant_id expected_subscription_id expected_operator_oid ledger_path ledger_id "
    "ledger_genesis_sha256 base_schema_sha256 database_collation schema_change_window "
    "approval_reference"
)
REVIEW_FIELDS = (
    "format reviewer_kind reviewer_ref author_refs independent_of_authors candidate_sha256 "
    "validation_event_sha256 validation_evidence policy_sha256 source_set_sha256 "
    "query_set_sha256 decision findings reviewed_at_utc"
)
OWNER_FIELDS = (
    "format workflow_id operator_oid owner_person_ref policy_sha256 target_evidence_sha256 "
    "candidate_sha256 validation_event_sha256 validation_evidence technical_review validation_completion release_id "
    "review_event_id publication_event_id decision accepts_unresolved_import_history "
    "accepts_unproven_historical_session_closure preserves_population_hold "
    "permits_hosted_activation reviewed_at_utc not_before_utc expires_utc approval_basis"
)
COMPLETION_FIELDS = (
    "format workflow_id validation_permit_id validation_run_id validation_attempt_sha256 "
    "validation_permit_sha256 validation_evidence_sha256 attested_by operator_oid transport "
    "cli_exit_code received_at_utc successful_result successful_result_sha256"
)
RESULT_FIELDS = (
    "mode phase outcome run_id code evidence_sha256 candidate_sha256 release_id "
    "catalog_bytes_sha256 historical_write_hold caveats"
)
ATTEMPT_FIELDS = (
    "format workflow_id mode permit_id run_id config_sha256 policy_sha256 permit_sha256 "
    "started_at_utc"
)
EVIDENCE_FIELDS = (
    "format workflow_id mode run_id permit_sha256 input_hashes started_at_utc completed_at_utc "
    "identity_comparisons dispatches passes candidate new_rows commit_attempted "
    "commit_acknowledged rollback_confirmed idle_confirmed closed worker_dead worker_exitcode "
    "code cleanup_code outcome historical_ledger_before_sha256 historical_ledger_after_sha256 "
    "caveats"
)
SUCCESSES = {
    "install": "installed-unverified", "inspect-install": "installed-verified",
    "validate-current": "validated-current", "publish": "committed-unverified",
    "inspect-release": "published-current-contents-verified",
}


def _successful_publish(evidence):
    return (evidence is not None and evidence["outcome"] == SUCCESSES["publish"]
            and evidence["code"] is None and evidence["idle_confirmed"] is True
            and evidence["closed"] is True and evidence["worker_dead"] is True
            and evidence["commit_attempted"] is True and evidence["commit_acknowledged"] is True
            and evidence["cleanup_code"] is None
            and type(evidence["worker_exitcode"]) is int and evidence["worker_exitcode"] == 0)


def _original_ref_snapshot(snapshots, ref):
    """Exceptional inspection's explicit Ref, with the amendment's safe codes."""
    exact(ref, "path sha256", "approval-denied")
    hash_value(ref["sha256"], "approval-denied")
    try:
        normalized_path(ref["path"])
    except PublicationError:
        raise PublicationError("approval-denied") from None
    try:
        raw = snapshots.read(ref["path"], 16384)
    except OSError:
        raise PublicationError("custody-invalid") from None
    check(sha(raw) == ref["sha256"], "artifact-mismatch")
    return raw


def _decode_original_permit(raw):
    try:
        return exact(decode(raw, 16384), PERMIT_FIELDS, "approval-denied")
    except PublicationError as exc:
        raise PublicationError("bounds-exceeded" if exc.code == "bounds-exceeded"
                               else "approval-denied") from None


def normalized_path(path):
    check(type(path) is str and os.path.isabs(path) and os.path.normpath(path) == path
          and "\0" not in path, "request-invalid")
    return path


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_uid, info.st_mode, info.st_nlink)


def protected_open(path, *, directory=False):
    """Walk every component without following links; protect all private ancestors."""
    normalized_path(path)
    parts = Path(path).parts
    # Private inputs must stay in the repository's ignored .local area. An
    # independent worktree may reference the original repository's .local area.
    check(".local" in parts and "ontology" in parts[:parts.index(".local")],
          "custody-invalid")
    descriptors = []
    try:
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        descriptors.append(fd)
        private = False
        for index, part in enumerate(parts[1:], 1):
            last = index == len(parts) - 1
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
            if not last or directory:
                flags |= os.O_DIRECTORY
            fd = os.open(part, flags, dir_fd=descriptors[-1])
            descriptors.append(fd)
            private = private or part == ".local"
            info = os.fstat(fd)
            is_directory = not last or directory
            if private:
                check(info.st_uid == os.geteuid()
                      and stat.S_IMODE(info.st_mode) == (0o700 if is_directory else 0o600),
                      "custody-invalid")
            check(stat.S_ISDIR(info.st_mode) if is_directory else
                  stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "custody-invalid")
        return descriptors.pop()
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def snapshot_fd(fd, limit, *, empty=False):
    before = os.fstat(fd)
    check((0 if empty else 1) <= before.st_size <= limit, "bounds-exceeded")
    raw = bytearray()
    while len(raw) <= limit:
        chunk = os.read(fd, min(65536, limit + 1 - len(raw)))
        if not chunk:
            break
        raw.extend(chunk)
    check(_identity(before) == _identity(os.fstat(fd)) and len(raw) == before.st_size,
          "custody-invalid")
    return bytes(raw)


class Snapshots:
    def __init__(self):
        self.raw = {}
        self.identities = {}
        self.latching_paths = set()

    def read(self, path, limit, *, empty=False):
        if path not in self.raw:
            fd = protected_open(path)
            try:
                identity = _identity(os.fstat(fd))
                raw = snapshot_fd(fd, limit, empty=empty)
                other = protected_open(path)
                try:
                    check(identity == _identity(os.fstat(other)), "custody-invalid")
                finally:
                    os.close(other)
                self.raw[path], self.identities[path] = raw, identity
            finally:
                os.close(fd)
        check((0 if empty else 1) <= len(self.raw[path]) <= limit, "bounds-exceeded")
        return self.raw[path]

    def ref(self, ref, limit):
        exact(ref, "path sha256", "config-invalid")
        hash_value(ref["sha256"])
        raw = self.read(ref["path"], limit)
        check(sha(raw) == ref["sha256"], "artifact-mismatch")
        return raw

    def recheck(self):
        for path, raw in tuple(self.raw.items()):
            try:
                fd = protected_open(path)
                try:
                    check(_identity(os.fstat(fd)) == self.identities[path], "custody-invalid")
                    check(snapshot_fd(fd, max(1, len(raw)), empty=True) == raw, "custody-invalid")
                finally:
                    os.close(fd)
            except Exception:
                if path in self.latching_paths:
                    raise PublicationError("publication-latched") from None
                raise

    def hashes(self):
        return {p: sha(raw) for p, raw in self.raw.items()}


def repository_bytes(path, limit=512 * 1024):
    check(path in SOURCE_PATHS or path in (MANIFEST_PATH, ORIGINAL_MANIFEST_PATH),
          "artifact-mismatch")
    descriptors = []
    try:
        descriptors.append(os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
        for part in path.split("/")[:-1]:
            descriptors.append(os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                       dir_fd=descriptors[-1]))
        fd = os.open(path.split("/")[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=descriptors[-1])
        descriptors.append(fd)
        info = os.fstat(fd)
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "artifact-mismatch")
        raw = snapshot_fd(fd, limit)
        check(_identity(info) == _identity(os.stat(path.split("/")[-1],
              dir_fd=descriptors[-2], follow_symlinks=False)), "artifact-mismatch")
        return raw
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def source_set_sha256():
    return digest({path: sha(repository_bytes(path)) for path in SOURCE_PATHS})


def load_artifacts():
    from adapters.demo_publication_odbc import registry_document

    artifacts = {path: repository_bytes(path) for path in SOURCE_PATHS}
    raw_manifest = repository_bytes(MANIFEST_PATH, 256 * 1024)
    manifest = exact(decode(raw_manifest, 256 * 1024),
                     "format extension_id sql_sha256 submissions before_inventory "
                     "new_inventory triggers allowed_internal_types registry source_hashes",
                     "artifact-mismatch")
    check(manifest["format"] == "i2-demo-publication-migration-v1"
          and manifest["extension_id"] == "i2-demo-publication-1"
          and manifest["source_hashes"] == {p: sha(raw) for p, raw in artifacts.items()}
          and manifest["registry"] == registry_document(), "artifact-mismatch")
    raw_sql = artifacts[SQL_PATH]
    check(manifest["sql_sha256"] == sha(raw_sql), "artifact-mismatch")
    before = exact(manifest["before_inventory"], "path member sha256", "artifact-mismatch")
    check(before["path"] == "ontology/migrations/0003_i2_demo_population_corrected.manifest.json"
          and before["member"] == "after_inventory"
          and digest(decode(artifacts[before["path"]])[before["member"]]) == before["sha256"],
          "artifact-mismatch")
    offset = 0
    check(len(manifest["submissions"]) == 7, "artifact-mismatch")
    slices = []
    for ordinal, item in enumerate(manifest["submissions"], 1):
        exact(item, "ordinal operation byte_offset byte_length sha256", "artifact-mismatch")
        check(item["ordinal"] == ordinal and item["byte_offset"] == offset
              and type(item["byte_length"]) is int and item["byte_length"] > 0,
              "artifact-mismatch")
        raw = raw_sql[offset:offset + item["byte_length"]]
        check(len(raw) == item["byte_length"] and sha(raw) == item["sha256"],
              "artifact-mismatch")
        slices.append(raw.decode("ascii"))
        offset += len(raw)
    check(offset == len(raw_sql), "artifact-mismatch")
    from adapters.demo_publication_odbc import INSERTS, NEW_TABLES
    check(slices[-1].strip() == INSERTS[NEW_TABLES[0]], "artifact-mismatch")
    for index, table in enumerate(NEW_TABLES):
        check(slices[index].startswith("CREATE TABLE ontology_i2.[" + table + "]"),
              "artifact-mismatch")
        trigger = ("CREATE TRIGGER ontology_i2.TR_" + table + "_AppendOnly ON "
                   "ontology_i2." + table + " AFTER UPDATE, DELETE AS BEGIN SET NOCOUNT ON; "
                   "THROW 51019, 'demo-publication-append-only', 1; END;")
        check(slices[index + 3].strip() == trigger
              and manifest["triggers"][table] == trigger, "artifact-mismatch")
    # Independently pin every old manifest's transitive artifact map. None of
    # their orchestration/registry/recovery modules is imported or executed.
    for path, raw in artifacts.items():
        if path.endswith(".manifest.json"):
            document = decode(raw, 512 * 1024)
            for entry in document.get("artifacts", []):
                check(entry["path"] in artifacts
                      and sha(artifacts[entry["path"]]) == entry["raw_sha256"],
                      "artifact-mismatch")
    return artifacts, manifest, raw_manifest, slices


def _profile(population, target):
    from adapters.sql_profile import GovernmentDatabaseProfile

    profile = exact(population["profile"], "host database authority scope encrypt "
                    "trust_server_certificate hostname_validation", "config-invalid")
    check(all(type(profile[k]) is str for k in ("host", "database", "authority", "scope"))
          and all(type(profile[k]) is bool for k in
                  ("encrypt", "trust_server_certificate", "hostname_validation")),
          "config-invalid")
    admitted = GovernmentDatabaseProfile(**profile)
    admitted.validate(frozenset({(admitted.host, admitted.database)}))
    check(target["format"] == "i2-draft-demo-target-v1"
          and target["profile"] == profile and target["workspace_name"] == "ontology"
          and target["display_database"] == "ontology_catalog"
          and target["physical_mapping_verified"] is True, "target-mismatch")
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_id"):
        uuid(population[key])
    for key in ("expected_tenant_id", "expected_subscription_id", "expected_operator_oid",
                "ledger_path", "ledger_id", "ledger_genesis_sha256"):
        check(target[key] == population[key], "target-mismatch")
    identifier(population["expected_sql_principal"])
    identifier(target["database_collation"])
    identifier(target["approval_reference"])
    anchor_window = exact(target["schema_change_window"], "not_before_utc expires_utc reference")
    check(utc(anchor_window["not_before_utc"]) < utc(anchor_window["expires_utc"]),
          "config-invalid")
    identifier(anchor_window["reference"])
    return admitted


def _review_inputs(inputs, snapshots):
    permit = inputs["permit"]
    owner = review = evidence = None
    if permit["owner_approval"] is not None:
        owner = decode(snapshots.ref(permit["owner_approval"], 16384))
        check(type(owner) is dict and "validation_completion" in owner, "publication-latched")
        owner = exact(owner, OWNER_FIELDS)
        review = exact(decode(snapshots.ref(permit["technical_review"], 16384)), REVIEW_FIELDS)
        check(owner["format"] == "i2-demo-publication-owner-approval-v1"
              and review["format"] == "i2-demo-publication-technical-review-v1",
              "artifact-format-unsupported")
        for value in (owner, review):
            for key, child in value.items():
                if key.endswith("_sha256"):
                    hash_value(child)
            utc(value["reviewed_at_utc"])
        for key in ("workflow_id", "operator_oid", "release_id", "review_event_id",
                    "publication_event_id"):
            uuid(owner[key])
        identifier(owner["owner_person_ref"], person=True)
        check(owner["decision"] == "publish-current-synthetic-contents"
              and all(owner[k] is True for k in (
                  "accepts_unresolved_import_history", "accepts_unproven_historical_session_closure",
                  "preserves_population_hold"))
              and owner["permits_hosted_activation"] is False, "review-invalid")
        check(review["reviewer_kind"] in ("human", "agent")
              and review["independent_of_authors"] is True
              and type(review["author_refs"]) is list and 1 <= len(review["author_refs"]) <= 8
              and len(set(review["author_refs"])) == len(review["author_refs"])
              and review["findings"] == [], "review-invalid")
        identifier(review["reviewer_ref"])
        for ref in review["author_refs"]:
            identifier(ref)
        snapshots.ref(owner["approval_basis"], 16384)
        snapshots.ref(owner["technical_review"], 16384)
        check(owner["validation_evidence"] == review["validation_evidence"], "review-invalid")
        evidence = exact(decode(snapshots.ref(review["validation_evidence"], 2 * MIB), 2 * MIB),
                         EVIDENCE_FIELDS)
        check_window(permit, owner, 180)
    inputs.update(owner=owner, review=review, validation_evidence=evidence)


def _load_install_recovery(inputs):
    try:
        _snapshot_install_recovery(inputs)
    except PublicationError as exc:
        raise PublicationError("approval-denied" if exc.code in (
            "payload-invalid", "config-invalid", "request-invalid") else exc.code) from None
    except OSError:
        raise PublicationError("custody-invalid") from None
    except (KeyError, TypeError, ValueError):
        raise PublicationError("approval-denied") from None


def _snapshot_install_recovery(inputs):
    """Snapshot the explicit compatibility packet, never discover old code."""
    snapshots, permit, policy = (inputs[k] for k in ("snapshots", "permit", "policy"))
    inputs["recovery"] = None
    ref = permit["install_recovery"]
    if ref is None:
        return
    check(inputs["mode"] != "install", "approval-denied")

    def read_ref(value, limit):
        exact(value, "path sha256", "approval-denied")
        try:
            return snapshots.ref(value, limit)
        except OSError:
            raise PublicationError("custody-invalid") from None

    declaration = exact(decode(read_ref(ref, 32768), 32768), RECOVERY_FIELDS, "approval-denied")
    check(declaration["format"] == "i2-demo-publication-install-recovery-v1"
          and declaration["purpose"] == "one-failed-install-parser-compatibility"
          and declaration["approval_basis"] == "existing-target-approval-exact-parser-recovery"
          and declaration["workflow_id"] == policy["workflow_id"] == RECOVERY_ANCHORS["workflow_id"]
          and declaration["owner_person_ref"] == policy["owner_person_ref"], "approval-denied")
    try:
        identifier(declaration["review_reference"])
    except PublicationError:
        raise PublicationError("approval-denied") from None
    for key in ("custody_device", "custody_inode"):
        check(type(declaration[key]) is int and declaration[key] == policy[key], "custody-invalid")
    for key in ("config_sha256", "policy_sha256", "query_set_sha256"):
        check(declaration[key] == permit[key], "approval-denied")
    for key, name in (("original_source_set_sha256", "source"),
                      ("original_extension_rows_sha256", "extension")):
        check(declaration[key] == RECOVERY_ANCHORS[name], "approval-denied")
    check(declaration["corrected_manifest_sha256"] == permit["manifest_sha256"]
          and declaration["corrected_source_set_sha256"] == permit["source_set_sha256"],
          "approval-denied")
    root = Path(inputs["config"]["custody_directory"])
    for key, suffix in (("install_attempt", ".attempt"), ("failed_install_evidence", ".evidence.json")):
        check(declaration[key]["path"] ==
              str(root / (policy["workflow_id"] + ".install" + suffix)), "custody-invalid")
    # Compatibility files must not create new admitted custody-directory names.
    for value in (ref, declaration["install_permit"], declaration["original_manifest"]):
        check(not Path(value["path"]).is_relative_to(root), "custody-invalid")
    original_raw = read_ref(declaration["original_manifest"], 256 * 1024)
    original = exact(decode(original_raw, 256 * 1024),
                     "format extension_id sql_sha256 submissions before_inventory "
                     "new_inventory triggers allowed_internal_types registry source_hashes",
                     "approval-denied")
    check(sha(original_raw) == RECOVERY_ANCHORS["manifest"]
          and repository_bytes(ORIGINAL_MANIFEST_PATH, 256 * 1024) == original_raw,
          "artifact-mismatch")
    sources = declaration["original_sources"]
    check(type(sources) is list and 1 <= len(sources) <= 64, "bounds-exceeded")
    source_hashes, paths = {}, []
    for item in sources:
        exact(item, "repository_path artifact", "approval-denied")
        path = item["repository_path"]
        check(type(path) is str and path in SOURCE_PATHS and path not in source_hashes,
              "approval-denied")
        check(not Path(item["artifact"]["path"]).is_relative_to(root), "custody-invalid")
        source_hashes[path] = sha(read_ref(item["artifact"], 512 * 1024))
        paths.append(path)
    check(paths == sorted(paths) and set(paths) == set(SOURCE_PATHS)
          and original["source_hashes"] == source_hashes
          and digest(source_hashes) == RECOVERY_ANCHORS["source"], "artifact-mismatch")
    changed = declaration["changed_source_paths"]
    check(type(changed) is list and 1 <= len(changed) <= 4
          and all(type(p) is str and p in RECOVERY_SOURCE_PATHS for p in changed)
          and changed == sorted(set(changed)), "approval-denied")
    attempt = exact(decode(read_ref(declaration["install_attempt"], 4096)),
                    ATTEMPT_FIELDS, "custody-invalid")
    historical = exact(decode(read_ref(declaration["install_permit"], 16384)),
                       HISTORICAL_PERMIT_FIELDS, "approval-denied")
    evidence = exact(decode(read_ref(declaration["failed_install_evidence"], 2 * MIB), 2 * MIB),
                     EVIDENCE_FIELDS, "custody-invalid")
    report_ref = declaration["offline_validation"]
    report = None
    if report_ref is not None:
        check(not Path(report_ref["path"]).is_relative_to(root), "custody-invalid")
        report_raw = read_ref(report_ref, 16384)
        try:
            report = decode(report_raw, 16384)
        except PublicationError as exc:
            raise PublicationError("bounds-exceeded" if exc.code == "bounds-exceeded"
                                   else "publication-latched") from None
    else:
        check(inputs["mode"] == "validate-artifacts", "publication-latched")
    inputs["recovery"] = {
        "declaration": declaration, "manifest": original, "source_hashes": source_hashes,
        "attempt": attempt, "permit": historical, "evidence": evidence, "report": report,
    }


def _check_install_recovery(inputs):
    from demo_publication import validate_retained_install

    report = validate_retained_install(inputs)
    expected = inputs["recovery"]["report"]
    if expected is not None:
        check(canonical(expected) == canonical(report), "publication-latched")
    else:
        check(inputs["mode"] == "validate-artifacts", "publication-latched")
    return report


def _decode_inspection_permit(raw):
    """Only the explicit, consumed, read-only inspection has a legacy shape."""
    value = decode(raw, 16384)
    if type(value) is dict and set(value) == set(RECOVERY_INSPECTION_PERMIT_FIELDS.split()):
        return exact(value, RECOVERY_INSPECTION_PERMIT_FIELDS, "publication-latched")
    value = exact(value, PERMIT_FIELDS, "publication-latched")
    check(value["inspection_completion"] is None, "publication-latched")
    return value


def _load_inspection_completion(inputs):
    """Snapshot the external receipt; no invocation produces this assertion."""
    inputs["inspection_completion"] = inputs["inspection_permit"] = None
    needed = bool(inputs.get("recovery")) and inputs["mode"] in (
        "validate-current", "publish", "inspect-release")
    ref = inputs["permit"]["inspection_completion"]
    if not needed:
        check(ref is None, "approval-denied")
        return
    try:
        snapshots = inputs["snapshots"]
        exact(ref, "path sha256", "publication-latched")
        root = Path(inputs["config"]["custody_directory"])
        check(not Path(normalized_path(ref["path"])).is_relative_to(root), "publication-latched")
        completion = exact(decode(snapshots.ref(ref, 16384), 16384),
                           INSPECTION_COMPLETION_FIELDS, "publication-latched")
        permit_ref = exact(completion["inspection_permit"], "path sha256", "publication-latched")
        check(not Path(normalized_path(permit_ref["path"])).is_relative_to(root),
              "publication-latched")
        raw = snapshots.ref(permit_ref, 16384)
        inputs["inspection_permit"] = _decode_inspection_permit(raw)
        inputs["inspection_completion"] = completion
        snapshots.latching_paths.update((ref["path"], permit_ref["path"]))
    except Exception as exc:  # noqa: BLE001 -- Unsafe/partial external receipt never admits a mutation.
        raise PublicationError("bounds-exceeded" if getattr(exc, "code", None) ==
                               "bounds-exceeded" else "publication-latched") from None


def _retained(inputs, snapshots):
    """Validate actual retained read/reconciliation/provenance, not fixture shapes."""
    baseline, population = inputs["baseline"], inputs["population"]
    check(inputs["config"]["accepted_read"]["sha256"] == ACCEPTED_READ_SHA256,
          "baseline-invalid")
    reconciliation = decode(snapshots.ref(baseline["reconciliation"], 2 * MIB), 2 * MIB)
    check(reconciliation["format"] == "i2-draft-demo-evidence-v1"
          and reconciliation["outcome"] == "not-applied"
          and reconciliation["code"] == "readback-mismatch"
          and reconciliation["acknowledged_ddl"] == 0
          and len(reconciliation["observations"]) == 1, "baseline-invalid")
    observed = reconciliation["observations"][0]
    exact(observed, "identity metadata observed_at_utc schema tables")
    check(digest(observed["schema"]) == baseline["schema_sha256"], "baseline-invalid")
    check(digest(observed["schema"]) == inputs["manifest"]["before_inventory"]["sha256"],
          "schema-mismatch")
    read = decode(snapshots.ref(inputs["config"]["accepted_read"], 2 * MIB), 2 * MIB)
    check(read["format"] == "i2-demo-read-evidence-v1" and read["code"] is None
          and read["validation"] == "matched-current-state-only"
          and read["baseline"] == baseline and read["target"] == inputs["target"]
          and read["rollback_confirmed"] is True and read["closed"] is True
          and read["worker_dead"] is True and type(read["worker_exitcode"]) is int
          and read["worker_exitcode"] == 0 and read["cleanup_code"] is None
          and len(read["passes"]) == 2 and read["passes"][0] == read["passes"][1],
          "baseline-invalid")
    comparisons = read["identity_comparisons"]
    check(comparisons["matched"] is True and comparisons["cloud"] == "AzureUSGovernment"
          and comparisons["human_account"] is True
          and comparisons["claim_inspection_not_signature_verification"] is True
          and comparisons["operator_oid"] == population["expected_operator_oid"]
          and comparisons["tenant_id"] == population["expected_tenant_id"]
          and comparisons["subscription_id"] == population["expected_subscription_id"]
          and comparisons["audience"] in ("https://database.usgovcloudapi.net/",
                                          "https://database.usgovcloudapi.net")
          and comparisons["issuer"] in (
              f"https://sts.windows.net/{population['expected_tenant_id']}/",
              f"https://login.microsoftonline.us/{population['expected_tenant_id']}/v2.0"),
          "baseline-invalid")
    check(read["historical_ledger_before_sha256"] ==
          read["historical_ledger_after_sha256"] == baseline["historical_ledger"]["file_sha256"],
          "baseline-invalid")
    for key, rows in observed["metadata"].items():
        check(read["passes"][0][key] == rows, "baseline-invalid")
    from demo_publication import OLD_COLUMNS, validate_old_rows
    tables = {t: read["passes"][0]["rows:" + t] for t in OLD_COLUMNS}
    check(tables == {t: observed["tables"][t] for t in OLD_COLUMNS}, "baseline-invalid")
    validate_old_rows(tables, inputs)
    provenance = read["provenance"]
    check(provenance["demo_rows_sha256"] == baseline["demo_rows_sha256"]
          and provenance["baseline_sha256"] == inputs["config"]["baseline"]["sha256"]
          and provenance["projection_sha256"] == baseline["projection_sha256"]
          and provenance["endpoint_links"] == 4 and provenance["evidence_input_links"] == 5,
          "baseline-invalid")
    # The retained trace has 183 operations, including typed state probes. Its
    # hashes are provenance only; never execute/import the retained reader.
    check(type(read["trace"]) is list and len(read["trace"]) == 183, "baseline-invalid")
    for item in read["trace"]:
        exact(item, "operation sql_sha256 started_at_utc completed_at_utc count rows_sha256")
        identifier(item["operation"])
        hash_value(item["sql_sha256"])
        hash_value(item["rows_sha256"])
        check(type(item["count"]) is int and 0 <= item["count"] <= 512
              and utc(item["started_at_utc"]) <= utc(item["completed_at_utc"]),
              "baseline-invalid")
    reader = decode(snapshots.ref(inputs["config"]["reader_provenance"], 32768), 32768)
    check(reader["format"] == "offline-corrected-reader-provenance-v1"
          and reader["source_commit"] == "305e70102633c8b045f2bb93a9cedc1d597a9557"
          and reader["write_hold"] is True
          and reader["historical_input_sha256"]["baseline"] ==
          inputs["config"]["baseline"]["sha256"]
          and reader["runtime_query_set_sha256"] == read["admission"]["query_set_sha256"]
          and reader["runtime_reader_source_sha256"] == read["admission"]["reader_source_sha256"],
          "baseline-invalid")
    inputs.update(reconciliation=reconciliation, accepted_read=read, reader_provenance=reader)


def load_inputs(config_path, permit_path, mode):
    from adapters.demo_publication_odbc import query_set_sha256

    snapshots = Snapshots()
    raw_config, raw_permit = snapshots.read(config_path, 16384), snapshots.read(permit_path, 16384)
    config = exact(decode(raw_config), CONFIG_FIELDS, "config-invalid")
    check(config["format"] == "i2-demo-publication-config-v1", "artifact-format-unsupported")
    artifacts, manifest, raw_manifest, slices = load_artifacts()
    baseline_raw = snapshots.ref(config["baseline"], 32768)
    population_raw = snapshots.ref(config["population_config"], 16384)
    population = exact(decode(population_raw), POPULATION_FIELDS, "config-invalid")
    baseline = exact(decode(baseline_raw, 32768), BASELINE_FIELDS, "baseline-invalid")
    check(baseline["format"] == "i2-demo-current-state-baseline-v1"
          and baseline["historical_write_evidence"] == "instances-proof-missing-terminal-absent"
          and baseline["historical_session_closure"] == "unproven"
          and baseline["write_hold"] is True
          and sha(population_raw) == baseline["population_config_sha256"] == POPULATION_SHA256,
          "baseline-invalid")
    identifier(baseline["reconciliation_review_reference"])
    target_raw = snapshots.read(population["target_evidence_path"], 16384)
    check(sha(target_raw) == population["target_evidence_sha256"] ==
          baseline["target_evidence_sha256"] == TARGET_SHA256, "target-mismatch")
    target = exact(decode(target_raw), TARGET_FIELDS, "config-invalid")
    admitted = _profile(population, target)
    ledger = exact(baseline["historical_ledger"],
                   "path ledger_id genesis_sha256 size_bytes file_sha256")
    for key, other in (("path", "ledger_path"), ("ledger_id", "ledger_id"),
                       ("genesis_sha256", "ledger_genesis_sha256")):
        check(ledger[key] == population[other], "baseline-invalid")
    check(type(ledger["size_bytes"]) is int and 1 <= ledger["size_bytes"] <= 8 * MIB,
          "baseline-invalid")
    for key in ("file_sha256", "genesis_sha256"):
        hash_value(ledger[key])
    raw_policy = snapshots.ref(config["policy"], 16384)
    policy = exact(decode(raw_policy), POLICY_FIELDS, "config-invalid")
    check(policy["format"] == "i2-demo-publication-policy-v1"
          and policy["scope"] == "new-synthetic-current-contents-publication-only"
          and policy["historical_write_hold"] is True
          and policy["historical_session_closure"] == "unproven"
          and policy["ordinary_population_admission"] == "blocked"
          and policy["technical_review_required"] is True
          and policy["human_owner_acceptance_required"] is True, "approval-denied")
    uuid(policy["workflow_id"])
    uuid(policy["operator_oid"])
    identifier(policy["owner_person_ref"], person=True)
    check(type(policy["custody_device"]) is int and 0 <= policy["custody_device"] <= 2**63 - 1
          and type(policy["custody_inode"]) is int and 1 <= policy["custody_inode"] <= 2**63 - 1,
          "config-invalid")
    for key, expected in {
        "population_config_sha256": sha(population_raw),
        "target_evidence_sha256": sha(target_raw), "baseline_sha256": sha(baseline_raw),
        "accepted_read_sha256": config["accepted_read"]["sha256"],
        "historical_ledger_sha256": ledger["file_sha256"],
        "custody_directory": config["custody_directory"],
        "operator_oid": population["expected_operator_oid"],
    }.items():
        check(policy[key] == expected, "approval-denied")
    snapshots.ref(policy["approval_basis"], 16384)
    permit = decode(raw_permit)
    if (type(permit) is dict and permit.get("install_recovery") is not None
            and mode in ("validate-current", "publish", "inspect-release")):
        check(permit.get("inspection_completion") is not None, "publication-latched")
    permit = exact(permit, PERMIT_FIELDS, "approval-denied")
    check(permit["format"] == "i2-demo-publication-permit-v1"
          and permit["mode"] == mode and mode in MODES
          and type(permit["max_attempts"]) is int and permit["max_attempts"] == 1,
          "approval-denied")
    if mode != "inspect-release":
        check(permit["original_publish_permit"] is None, "approval-denied")
    for key in ("workflow_id", "permit_id", "run_id", "expected_operator_oid"):
        uuid(permit[key])
    try:
        identifier(permit["approval_reference"])
    except PublicationError:
        raise PublicationError("approval-denied") from None
    for key, expected in {
        "workflow_id": policy["workflow_id"], "config_sha256": sha(raw_config),
        "policy_sha256": sha(raw_policy), "manifest_sha256": sha(raw_manifest),
        "source_set_sha256": digest(manifest["source_hashes"]),
        "query_set_sha256": query_set_sha256(),
        "expected_operator_oid": policy["operator_oid"],
    }.items():
        check(permit[key] == expected, "approval-denied")
    check(type(permit["expected_event_count"]) is int, "approval-denied")
    expected_count = 1 if mode == "publish" else 3 if mode == "inspect-release" else 0
    check(permit["expected_event_count"] == expected_count, "approval-denied")
    if expected_count == 0:
        check(permit["expected_event_tip_sha256"] is None, "approval-denied")
    elif mode == "publish" or permit["expected_event_tip_sha256"] is not None:
        hash_value(permit["expected_event_tip_sha256"])
    approved = mode in ("publish", "inspect-release")
    check((permit["owner_approval"] is not None) == approved
          and (permit["technical_review"] is not None) == approved, "owner-approval-missing")
    check_window(permit, remaining=180)
    inputs = {
        "config": config, "policy": policy, "permit": permit, "baseline": baseline,
        "population": population, "target": target, "profile": admitted, "mode": mode,
        "artifacts": artifacts, "manifest": manifest, "slices": slices,
        "snapshots": snapshots, "permit_sha256": sha(raw_permit),
        "config_path": config_path, "permit_path": permit_path,
    }
    _retained(inputs, snapshots)
    _load_install_recovery(inputs)
    _load_inspection_completion(inputs)
    _review_inputs(inputs, snapshots)
    predecessor = permit["predecessor_evidence"]
    if mode in ("install", "validate-artifacts"):
        check(predecessor is None, "approval-denied")
    elif predecessor is not None:
        prior = exact(decode(snapshots.ref(predecessor, 2 * MIB), 2 * MIB), EVIDENCE_FIELDS)
        inputs["predecessor"] = prior
        expected_mode = PHASES[PHASES.index(mode) - 1]
        check(prior["mode"] == expected_mode and prior["workflow_id"] == policy["workflow_id"],
              "approval-denied")
        if mode == "inspect-install" and inputs["recovery"]:
            check(predecessor == inputs["recovery"]["declaration"]["failed_install_evidence"]
                  and prior == inputs["recovery"]["evidence"], "publication-latched")
        elif mode != "inspect-release":
            check(prior["code"] is None and prior["outcome"] == SUCCESSES[expected_mode]
                  and prior["closed"] is True and prior["idle_confirmed"] is True
                  and prior["worker_dead"] is True,
                  "publication-latched")
    else:
        check(mode == "inspect-release", "approval-denied")
    if mode == "inspect-release":
        exceptional = not _successful_publish(inputs.get("predecessor"))
        check((permit["original_publish_permit"] is not None) == exceptional, "approval-denied")
        if exceptional:
            original_raw = _original_ref_snapshot(snapshots, permit["original_publish_permit"])
            inputs["original_publish_snapshot"] = _decode_original_permit(original_raw)
        else:
            hash_value(permit["expected_event_tip_sha256"], "approval-denied")
    fd = protected_open(config["custody_directory"], directory=True)
    try:
        check((os.fstat(fd).st_dev, os.fstat(fd).st_ino) ==
              (policy["custody_device"], policy["custody_inode"]), "custody-invalid")
    finally:
        os.close(fd)
    return inputs


class PublicationCustody:
    def __init__(self, inputs):
        self.inputs = inputs
        self.ledger_fd = self.directory_fd = -1
        self.ledger_identity = None
        self.reserved = False
        self.attempts = {}
        self.evidence_rows = {}

    def open(self):
        binding = self.inputs["baseline"]["historical_ledger"]
        self.ledger_fd = protected_open(binding["path"])
        try:
            fcntl.flock(self.ledger_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PublicationError("attempt-consumed") from None
        self.ledger_identity = _identity(os.fstat(self.ledger_fd))
        raw = snapshot_fd(self.ledger_fd, 8 * MIB)
        check(len(raw) == binding["size_bytes"] and sha(raw) == binding["file_sha256"]
              and raw.endswith(b"\n"), "custody-invalid")
        self.inputs["snapshots"].raw[binding["path"]] = raw
        self.inputs["snapshots"].identities[binding["path"]] = self.ledger_identity
        lines = raw[:-1].split(b"\n")
        genesis = decode(lines[0])
        check(genesis == {
            "format": "i2-draft-demo-ledger-v1", "ledger_id": binding["ledger_id"],
            "profile_sha256": digest(self.inputs["population"]["profile"]),
        } and canonical(genesis) == lines[0] and sha(lines[0]) == binding["genesis_sha256"],
            "custody-invalid")
        previous = sha(lines[0])
        for sequence, line in enumerate(lines[1:], 1):
            entry = exact(decode(line), "sequence previous_sha256 kind data")
            check(type(entry["sequence"]) is int and entry["sequence"] == sequence
                  and entry["previous_sha256"] == previous and canonical(entry) == line
                  and entry["kind"] in ("reserve", "intent", "complete", "outcome",
                                        "recovery-completion", "pre-dispatch-disposition")
                  and type(entry["data"]) is dict, "custody-invalid")
            if entry["kind"] == "outcome" and entry["data"]["evidence_sha256"] is not None:
                data = entry["data"]
                raw_evidence = self.inputs["snapshots"].read(data["evidence_path"], 2 * MIB)
                check(sha(raw_evidence) == data["evidence_sha256"], "custody-invalid")
            previous = sha(line)
        self.directory_fd = protected_open(self.inputs["config"]["custody_directory"], directory=True)
        self.recheck()
        return self

    def recheck(self):
        inputs = self.inputs
        fd = protected_open(inputs["population"]["ledger_path"])
        try:
            check(self.ledger_identity == _identity(os.fstat(fd)) ==
                  _identity(os.fstat(self.ledger_fd)), "custody-invalid")
        finally:
            os.close(fd)
        os.lseek(self.ledger_fd, 0, os.SEEK_SET)
        check(sha(snapshot_fd(self.ledger_fd, 8 * MIB)) ==
              inputs["policy"]["historical_ledger_sha256"], "custody-invalid")
        fd = protected_open(inputs["config"]["custody_directory"], directory=True)
        try:
            expected = (inputs["policy"]["custody_device"], inputs["policy"]["custody_inode"])
            check((os.fstat(fd).st_dev, os.fstat(fd).st_ino) ==
                  (os.fstat(self.directory_fd).st_dev, os.fstat(self.directory_fd).st_ino) ==
                  expected, "custody-invalid")
        finally:
            os.close(fd)
        inputs["snapshots"].recheck()
        check(all(repository_bytes(path) == raw for path, raw in inputs["artifacts"].items())
              and sha(repository_bytes(MANIFEST_PATH, 256 * 1024)) ==
              inputs["permit"]["manifest_sha256"], "artifact-mismatch")

    def scan(self):
        inputs, names, charged = self.inputs, [], 0
        workflow = inputs["policy"]["workflow_id"]
        allowed = {workflow + "." + phase + suffix: (phase, suffix)
                   for phase in PHASES for suffix in (".attempt", ".evidence.json")}
        with os.scandir(self.directory_fd) as entries:
            for entry in entries:
                check(len(names) < 16 and entry.name in allowed, "custody-invalid")
                names.append(entry.name)
        for name in names:
            phase, suffix = allowed[name]
            path = str(Path(inputs["config"]["custody_directory"]) / name)
            raw = inputs["snapshots"].read(path, 4096 if suffix == ".attempt" else 2 * MIB)
            if suffix == ".attempt":
                charged += len(raw)
                check(charged <= 65536, "bounds-exceeded")
                header = exact(decode(raw), ATTEMPT_FIELDS)
                check(header["format"] == "i2-demo-publication-attempt-v1"
                      and header["workflow_id"] == workflow and header["mode"] == phase
                      and header["config_sha256"] == inputs["permit"]["config_sha256"]
                      and header["policy_sha256"] == inputs["permit"]["policy_sha256"]
                      and raw == canonical(header), "custody-invalid")
                for key in ("permit_id", "run_id"):
                    uuid(header[key])
                hash_value(header["permit_sha256"])
                utc(header["started_at_utc"])
                self.attempts[phase] = header
            else:
                evidence = exact(decode(raw, 2 * MIB), EVIDENCE_FIELDS)
                check(evidence["format"] == "i2-demo-publication-evidence-v1"
                      and evidence["mode"] == phase and evidence["workflow_id"] == workflow
                      and evidence["caveats"] == list(CAVEATS), "custody-invalid")
                self.evidence_rows[phase] = evidence
        check(set(self.evidence_rows) <= set(self.attempts), "custody-invalid")
        permits, runs = set(), set()
        for phase, header in self.attempts.items():
            check(header["permit_id"] not in permits and header["run_id"] not in runs,
                  "custody-invalid")
            permits.add(header["permit_id"])
            runs.add(header["run_id"])
            if phase in self.evidence_rows:
                evidence = self.evidence_rows[phase]
                check(evidence["run_id"] == header["run_id"]
                      and evidence["permit_sha256"] == header["permit_sha256"], "custody-invalid")
        recovery = inputs.get("recovery")
        if recovery:
            _check_install_recovery(inputs)
            check(self.attempts.get("install") == recovery["attempt"]
                  and self.evidence_rows.get("install") == recovery["evidence"], "custody-invalid")
        current, permit = inputs["mode"], inputs["permit"]
        check(current not in self.attempts and current not in self.evidence_rows,
              "attempt-consumed")
        check(permit["permit_id"] not in permits and permit["run_id"] not in runs,
              "attempt-consumed")
        required = PHASES[:PHASES.index(current)]
        if current == "inspect-release":
            # Inspection may reconcile a crashed publish, not repeat it.
            check("publish" in self.attempts, "custody-invalid")
            publish_header = self.attempts["publish"]
            inputs["publish_run_id"] = publish_header["run_id"]
            required = required[:-1]
        for phase in required:
            if phase == "install" and recovery:
                # Only this fully bound historical failure replaces the ordinary
                # install prerequisite; it never becomes a successful install.
                continue
            evidence = self.evidence_rows.get(phase)
            check(evidence is not None and evidence["code"] is None
                  and evidence["outcome"] == SUCCESSES[phase]
                  and evidence["closed"] is True and evidence["worker_dead"] is True
                  and evidence["idle_confirmed"] is True, "publication-latched")
            if recovery:
                if phase == "inspect-install":
                    self._inspection_completion()
                self._recovery_lineage(phase)
        if current != "install":
            installed = self.evidence_rows["install"]
            installed_passes = installed["passes"]
            check(type(installed_passes) is list and len(installed_passes) == 2
                  and installed_passes[0] == installed_passes[1]
                  and installed["new_rows"]["acknowledged_ddl"] == 7
                  and (recovery or
                       installed["new_rows"]["installed_capture"] == installed_passes[0]),
                  "custody-invalid")
            extension_rows = installed_passes[0]["rows:DemoPublicationExtension"]
            check(type(extension_rows) is list and len(extension_rows) == 1, "custody-invalid")
            extension = exact(extension_rows[0], " ".join(NEW_COLUMNS["DemoPublicationExtension"]),
                              "custody-invalid")
            check(extension["install_run_id"] == installed["run_id"] ==
                  self.attempts["install"]["run_id"], "custody-invalid")
            inputs["install_extension"] = dict(extension)
            inputs["install_run_id"] = self.attempts["install"]["run_id"]
            if recovery:
                inputs["installed_capture"] = installed_passes[0]
        if inputs.get("predecessor") is not None:
            prior = inputs["predecessor"]
            check(self.evidence_rows.get(prior["mode"]) == prior, "custody-invalid")
        if current in ("validate-current", "publish", "inspect-release"):
            installed = self.evidence_rows["inspect-install"]
            if recovery:
                check(len(installed["passes"]) == 2
                      and installed["passes"][0] == installed["passes"][1] ==
                      recovery["evidence"]["passes"][0], "drift-detected")
            inputs["installed_capture"] = installed["passes"][0]
        if current in ("publish", "inspect-release"):
            check(self.evidence_rows["validate-current"] == inputs["validation_evidence"],
                  "review-invalid")
            self._validation_completion()
        if current == "inspect-release":
            check(inputs.get("predecessor") == self.evidence_rows.get("publish"),
                  "custody-invalid")
            inputs["publish_permit"] = self._publish_permit(publish_header)

    def _recovery_lineage(self, phase):
        """Bind each successful corrected predecessor's actual consumed permit."""
        inputs, header = self.inputs, self.attempts[phase]
        evidence = self.evidence_rows[phase]
        bindings = [path for path, value in evidence["input_hashes"].items()
                    if value == header["permit_sha256"]]
        check(len(bindings) == 1, "custody-invalid")
        try:
            raw = inputs["snapshots"].read(bindings[0], 16384)
        except OSError:
            raise PublicationError("custody-invalid") from None
        check(sha(raw) == header["permit_sha256"], "custody-invalid")
        if phase == "inspect-install":
            completion = inputs["inspection_completion"]
            check(completion is not None and completion["inspection_permit"] == {
                "path": bindings[0], "sha256": header["permit_sha256"]}, "publication-latched")
            prior = _decode_inspection_permit(raw)
        else:
            prior = exact(decode(raw, 16384), PERMIT_FIELDS, "approval-denied")
            check(prior["inspection_completion"] == inputs["permit"]["inspection_completion"],
                  "publication-latched")
        check(prior["format"] == "i2-demo-publication-permit-v1"
              and prior["mode"] == phase
              and prior["permit_id"] == header["permit_id"]
              and prior["run_id"] == header["run_id"],
              "approval-denied")
        check(prior["install_recovery"] == inputs["permit"]["install_recovery"],
              "publication-latched")
        for key in ("workflow_id", "config_sha256", "policy_sha256", "manifest_sha256",
                    "source_set_sha256", "query_set_sha256", "expected_operator_oid"):
            check(prior[key] == inputs["permit"][key], "artifact-mismatch")
        previous = PHASES[PHASES.index(phase) - 1]
        previous_path = str(Path(inputs["config"]["custody_directory"]) /
                            (inputs["policy"]["workflow_id"] + "." + previous + ".evidence.json"))
        check(prior["predecessor_evidence"] == {
            "path": previous_path, "sha256": sha(inputs["snapshots"].raw[previous_path])},
            "publication-latched")
        declaration = inputs["recovery"]["declaration"]
        refs = [inputs["permit"]["install_recovery"], declaration["offline_validation"],
                declaration["install_attempt"], declaration["install_permit"],
                declaration["failed_install_evidence"], declaration["original_manifest"]]
        refs.extend(item["artifact"] for item in declaration["original_sources"])
        if phase != "inspect-install":
            refs.extend((inputs["permit"]["inspection_completion"],
                         inputs["inspection_completion"]["inspection_permit"]))
        check(all(ref is not None and evidence["input_hashes"].get(ref["path"]) == ref["sha256"]
                  for ref in refs), "publication-latched")

    def _inspection_completion(self):
        """Bind actual external post-return inspection receipt before event 1."""
        inputs, code = self.inputs, "publication-latched"
        try:
            from adapters.demo_publication_odbc import CONTROLS
            from demo_publication import candidate_from_capture
            from operator_demo_publication import _statement

            completion = exact(inputs["inspection_completion"], INSPECTION_COMPLETION_FIELDS, code)
            result = exact(completion["successful_result"], RESULT_FIELDS, code)
            check(len(canonical(result)) <= 4096, "bounds-exceeded")
            policy, permit = inputs["policy"], inputs["inspection_permit"]
            attempt = self.attempts["inspect-install"]
            evidence = self.evidence_rows["inspect-install"]
            stem = str(Path(inputs["config"]["custody_directory"]) /
                       (policy["workflow_id"] + ".inspect-install"))
            raw = inputs["snapshots"].raw
            evidence_hash = sha(raw[stem + ".evidence.json"])
            check(completion["format"] == "i2-demo-publication-inspection-completion-v1"
                  and completion["workflow_id"] == policy["workflow_id"]
                  and completion["install_recovery"] == inputs["permit"]["install_recovery"]
                  and completion["inspection_permit_id"] == permit["permit_id"] == attempt["permit_id"]
                  and completion["inspection_run_id"] == permit["run_id"] ==
                  attempt["run_id"] == evidence["run_id"]
                  and completion["inspection_permit"]["sha256"] == attempt["permit_sha256"] ==
                  evidence["permit_sha256"] ==
                  sha(raw[completion["inspection_permit"]["path"]])
                  and completion["inspection_attempt_sha256"] == sha(raw[stem + ".attempt"])
                  and completion["inspection_evidence_sha256"] == evidence_hash
                  and completion["attested_by"] == policy["owner_person_ref"]
                  and completion["operator_oid"] == policy["operator_oid"], code)
            for key in ("workflow_id", "config_sha256", "policy_sha256", "manifest_sha256",
                        "source_set_sha256", "query_set_sha256", "expected_operator_oid",
                        "install_recovery"):
                check(permit[key] == inputs["permit"][key], code)
            check(permit["format"] == "i2-demo-publication-permit-v1"
                  and permit["mode"] == "inspect-install"
                  and permit.get("inspection_completion") is None
                  and permit["predecessor_evidence"] ==
                  inputs["recovery"]["declaration"]["failed_install_evidence"]
                  and type(permit["max_attempts"]) is int and permit["max_attempts"] == 1
                  and type(permit["expected_event_count"]) is int and permit["expected_event_count"] == 0
                  and all(permit[key] is None for key in (
                      "expected_event_tip_sha256", "owner_approval", "technical_review",
                      "original_publish_permit")), code)
            check(evidence["outcome"] == "installed-verified" and evidence["code"] is None
                  and evidence["cleanup_code"] is None
                  and all(evidence[key] is True for key in (
                      "rollback_confirmed", "idle_confirmed", "closed", "worker_dead"))
                  and evidence["commit_attempted"] is False
                  and evidence["commit_acknowledged"] is False
                  and type(evidence["worker_exitcode"]) is int and evidence["worker_exitcode"] == 0
                  and type(evidence["candidate"]) is dict, code)
            candidate_hash = digest(evidence["candidate"])
            candidate, _ = candidate_from_capture(
                evidence["passes"][0], {**inputs, "mode": "inspect-install", "permit": permit})
            check(canonical(candidate) == canonical(evidence["candidate"]), code)
            check(result["mode"] == "i2-demo-publication" and result["phase"] == "inspect-install"
                  and result["outcome"] == "installed-verified" and result["code"] is None
                  and result["run_id"] == attempt["run_id"]
                  and result["evidence_sha256"] == evidence_hash
                  and result["candidate_sha256"] == candidate_hash
                  and result["release_id"] is None and result["catalog_bytes_sha256"] is None
                  and result["historical_write_hold"] is True
                  and type(result["caveats"]) is list and result["caveats"] == list(CAVEATS)
                  and completion["successful_result_sha256"] == digest(result), code)
            transport, exit_code = completion["transport"], completion["cli_exit_code"]
            check((transport == "cli" and type(exit_code) is int and exit_code == 0)
                  or (transport == "library" and exit_code is None), code)
            check(utc(evidence["completed_at_utc"]) <= utc(completion["received_at_utc"])
                  <= utc(now()), code)
            reserved = utc(attempt["started_at_utc"])
            start, end = utc(permit["not_before_utc"]), utc(permit["expires_utc"])
            check(timedelta(0) < end - start <= timedelta(minutes=30)
                  and start <= reserved and reserved + timedelta(seconds=180) < end, code)
            registry = inputs["manifest"]["registry"]
            expected_operations = (
                ["identity-cli", "connect"]
                + [k for k in CONTROLS if k.startswith("setup:")]
                + ["state", "begin", "state"] + registry["installed_pass"] * 2
                + ["rollback", "state"])
            check(type(evidence["dispatches"]) is list and len(evidence["dispatches"]) <= 640, code)
            check([d["operation"] for d in evidence["dispatches"]] == expected_operations, code)
            previous_end = reserved
            for dispatch in evidence["dispatches"]:
                exact(dispatch, "operation sql_sha256 started_at_utc completed_at_utc code", code)
                check(dispatch["code"] is None, code)
                statement = _statement(inputs, dispatch["operation"])
                check(dispatch["sql_sha256"] == (sha(statement.encode("ascii")) if statement else None)
                      and previous_end <= utc(dispatch["started_at_utc"])
                      <= utc(dispatch["completed_at_utc"]) < end, code)
                previous_end = utc(dispatch["completed_at_utc"])
        except Exception as exc:  # noqa: BLE001 -- Every failed receipt binding keeps mutation latched.
            raise PublicationError("bounds-exceeded" if getattr(exc, "code", None) ==
                                   "bounds-exceeded" else code) from None

    def _validation_completion(self):
        """Check the outside human handoff, never manufacture receipt from evidence."""
        inputs, code = self.inputs, "publication-latched"
        try:
            owner, review, policy = (inputs[k] for k in ("owner", "review", "policy"))
            completion = exact(owner.get("validation_completion"), COMPLETION_FIELDS, code)
            result = exact(completion["successful_result"], RESULT_FIELDS, code)
            check(len(canonical(result)) <= 4096, "bounds-exceeded")
            attempt = self.attempts["validate-current"]
            evidence = self.evidence_rows["validate-current"]
            stem = str(Path(inputs["config"]["custody_directory"]) /
                       (policy["workflow_id"] + ".validate-current"))
            # scan() snapshotted these actual protected files under the held
            # ledger exclusion; hashes are not reconstructed from desired rows.
            attempt_hash = sha(inputs["snapshots"].raw[stem + ".attempt"])
            evidence_hash = sha(inputs["snapshots"].raw[stem + ".evidence.json"])
            check(completion["format"] == "i2-demo-publication-validation-completion-v1"
                  and completion["workflow_id"] == policy["workflow_id"] == attempt["workflow_id"]
                  and completion["validation_permit_id"] == attempt["permit_id"]
                  and completion["validation_run_id"] == attempt["run_id"] == evidence["run_id"]
                  and completion["validation_attempt_sha256"] == attempt_hash
                  and completion["validation_permit_sha256"] ==
                  attempt["permit_sha256"] == evidence["permit_sha256"]
                  and completion["validation_evidence_sha256"] == evidence_hash ==
                  owner["validation_evidence"]["sha256"] == review["validation_evidence"]["sha256"]
                  and completion["attested_by"] == policy["owner_person_ref"]
                  and completion["operator_oid"] == policy["operator_oid"], code)
            transport, exit_code = completion["transport"], completion["cli_exit_code"]
            check((transport == "cli" and type(exit_code) is int and exit_code == 0)
                  or (transport == "library" and exit_code is None), code)
            check(utc(evidence["completed_at_utc"]) <= utc(completion["received_at_utc"])
                  <= utc(owner["reviewed_at_utc"]), code)
            check(type(evidence["candidate"]) is dict, code)
            candidate_hash = digest(evidence["candidate"])
            check(result["mode"] == "i2-demo-publication"
                  and result["phase"] == "validate-current"
                  and result["outcome"] == "validated-current" and result["code"] is None
                  and result["run_id"] == attempt["run_id"]
                  and result["evidence_sha256"] == evidence_hash
                  and result["candidate_sha256"] == candidate_hash ==
                  owner["candidate_sha256"] == review["candidate_sha256"]
                  and result["release_id"] is None and result["catalog_bytes_sha256"] is None
                  and result["historical_write_hold"] is True
                  and type(result["caveats"]) is list and result["caveats"] == list(CAVEATS), code)
            hash_value(completion["successful_result_sha256"], code)
            check(completion["successful_result_sha256"] == digest(result), code)
        except Exception as exc:  # noqa: BLE001 -- Normalize malformed nested handoff data.
            raise PublicationError("bounds-exceeded" if getattr(exc, "code", None) ==
                                   "bounds-exceeded" else code) from None

    def _publish_permit(self, header):
        """Bind the consumed permit; never grant it renewed execution authority."""
        from demo_publication import (
            candidate_from_capture,
            check_reviews,
            validation_row,
        )

        inputs = self.inputs
        inspection = inputs["permit"]
        evidence = self.evidence_rows.get("publish")
        supplied_ref = inspection["original_publish_permit"]
        exceptional = not _successful_publish(evidence)
        check((supplied_ref is not None) == exceptional, "approval-denied")
        bindings = []
        if evidence is not None:
            check(type(evidence["input_hashes"]) is dict, "custody-invalid")
            for path, expected_hash in evidence["input_hashes"].items():
                if expected_hash == header["permit_sha256"]:
                    bindings.append({"path": path, "sha256": expected_hash})
            check(len(bindings) == 1, "custody-invalid")
        if exceptional:
            check(supplied_ref["sha256"] == header["permit_sha256"], "custody-invalid")
            if evidence is not None:
                check(bindings == [supplied_ref], "custody-invalid")
            raw = _original_ref_snapshot(inputs["snapshots"], supplied_ref)
            permit = _decode_original_permit(raw)
            check(permit == inputs["original_publish_snapshot"], "custody-invalid")
        else:
            try:
                raw = inputs["snapshots"].read(bindings[0]["path"], 16384)
            except OSError:
                raise PublicationError("custody-invalid") from None
            check(sha(raw) == header["permit_sha256"], "custody-invalid")
            permit = _decode_original_permit(raw)
        check(permit["format"] == "i2-demo-publication-permit-v1"
              and permit["mode"] == "publish" and permit["original_publish_permit"] is None
              and type(permit["max_attempts"]) is int and permit["max_attempts"] == 1
              and type(permit["expected_event_count"]) is int
              and permit["expected_event_count"] == 1, "approval-denied")
        for key in ("workflow_id", "permit_id", "run_id", "expected_operator_oid"):
            uuid(permit[key])
        identifier(permit["approval_reference"])
        for key in ("config_sha256", "policy_sha256", "manifest_sha256", "source_set_sha256",
                    "query_set_sha256", "expected_event_tip_sha256"):
            hash_value(permit[key], "approval-denied")
        check(permit["run_id"] == header["run_id"]
              and permit["permit_id"] == header["permit_id"]
              and permit["workflow_id"] == header["workflow_id"] == inspection["workflow_id"]
              and permit["config_sha256"] == header["config_sha256"] == inspection["config_sha256"]
              and permit["policy_sha256"] == header["policy_sha256"] == inspection["policy_sha256"]
              and permit["permit_id"] != inspection["permit_id"]
              and permit["run_id"] != inspection["run_id"],
              "custody-invalid")
        for key in ("manifest_sha256", "source_set_sha256", "query_set_sha256",
                    "expected_operator_oid", "install_recovery", "inspection_completion"):
            check(permit[key] == inspection[key], "approval-denied")
        owner, review = inputs["owner"], inputs["review"]
        check(permit["owner_approval"] == inspection["owner_approval"]
              and permit["technical_review"] == inspection["technical_review"]
              and permit["predecessor_evidence"] == owner["validation_evidence"] ==
              review["validation_evidence"], "review-invalid")
        validation_evidence = inputs["validation_evidence"]
        try:
            passes = validation_evidence["passes"]
            events = validation_evidence["new_rows"]["events"]
            check(len(passes) == 2 and passes[0] == passes[1] and len(events) == 1,
                  "review-invalid")
            candidate, _ = candidate_from_capture(passes[0], inputs)
            validation = events[0]
            event = decode(bytes.fromhex(validation["event_bytes"]), 32768)
            validation_inputs = {
                **inputs, "permit": {**inspection, "run_id": validation_evidence["run_id"]}}
            check(validation == validation_row(
                validation_inputs, candidate, passes, event["occurred_at_utc"]),
                "review-invalid")
            check(permit["expected_event_tip_sha256"] == validation["event_sha256"],
                  "review-invalid")
            check_reviews(inputs, candidate, validation)
        except (PublicationError, KeyError, TypeError, ValueError):
            raise PublicationError("review-invalid") from None
        try:
            reserved = utc(header["started_at_utc"])
            for window in (permit, owner):
                start, end = utc(window["not_before_utc"]), utc(window["expires_utc"])
                check(timedelta(0) < end - start <= timedelta(minutes=30)
                      and start <= reserved and reserved + timedelta(seconds=180) < end,
                      "approval-denied")
        except (PublicationError, KeyError, TypeError, ValueError):
            raise PublicationError("approval-denied") from None
        return permit

    def _create(self, suffix, raw):
        name = self.inputs["policy"]["workflow_id"] + "." + self.inputs["mode"] + suffix
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                     | os.O_CLOEXEC, 0o600, dir_fd=self.directory_fd)
        if suffix == ".attempt":
            self.reserved = True
        try:
            os.fchmod(fd, 0o600)
            position = 0
            while position < len(raw):
                written = os.write(fd, raw[position:position + 65536])
                check(written > 0, "evidence-failed")
                position += written
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(self.directory_fd)

    def reserve(self):
        self.scan()
        self.recheck()
        check_window(self.inputs["permit"], self.inputs["owner"], 180)
        permit = self.inputs["permit"]
        header = {
            "format": "i2-demo-publication-attempt-v1", "workflow_id": permit["workflow_id"],
            "mode": self.inputs["mode"], "permit_id": permit["permit_id"],
            "run_id": permit["run_id"], "config_sha256": permit["config_sha256"],
            "policy_sha256": permit["policy_sha256"],
            "permit_sha256": self.inputs["permit_sha256"], "started_at_utc": now(),
        }
        try:
            # Mark possible reservation before fsync; a partial file consumes it.
            self._create(".attempt", canonical(header))
        except FileExistsError:
            raise PublicationError("attempt-consumed") from None
        self.reserved = True
        path = str(Path(self.inputs["config"]["custody_directory"]) / (
            permit["workflow_id"] + "." + self.inputs["mode"] + ".attempt"))
        check(self.inputs["snapshots"].read(path, 4096) == canonical(header), "custody-invalid")

    def evidence(self, value):
        exact(value, EVIDENCE_FIELDS, "evidence-failed")
        raw = canonical(value)
        check(len(raw) <= 2 * MIB, "evidence-failed")
        self._create(".evidence.json", raw)
        self.recheck()
        return sha(raw)

    def close(self):
        failed = False
        for name in ("directory_fd", "ledger_fd"):
            fd = getattr(self, name)
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    failed = True
                setattr(self, name, -1)
        check(not failed, "cleanup-failed")


def execute(inputs, deadline, cli_runner, session_factory):
    from operator_demo_publication import supervise

    custody = PublicationCustody(inputs)
    run_id = evidence_hash = None
    result, failure, unreaped = {}, None, None
    started = now()
    try:
        custody.open()
        custody.reserve()
        run_id = inputs["permit"]["run_id"]
        result = supervise(inputs, deadline, custody, cli_runner, session_factory)
        unreaped = result.pop("_unreaped_process", None)
        check(result["worker_dead"] and result["closed"] and result["idle_confirmed"],
              "cleanup-failed")
        check(result["code"] is None, result["code"] or "sql-failed")
        custody.recheck()
        check_window(inputs["permit"], inputs["owner"])
        check(time.monotonic() < deadline, "timeout")
    except BaseException as exc:  # noqa: BLE001 -- Finalize reservation on cancellation.
        failure = failure_code(exc)
    finally:
        if custody.reserved:
            run_id = inputs["permit"]["run_id"]
            ledger_after = None
            try:
                custody.recheck()
                ledger_after = inputs["policy"]["historical_ledger_sha256"]
            except BaseException:  # noqa: BLE001 -- Retain failure without skipping evidence.
                failure = failure or "custody-invalid"
            commit_possible = result.get("commit_attempted", False)
            outcome = ("unknown" if commit_possible else "failed") if failure else SUCCESSES[inputs["mode"]]
            code = ("commit-outcome-unknown" if failure and commit_possible else failure)
            evidence = {
                "format": "i2-demo-publication-evidence-v1",
                "workflow_id": inputs["policy"]["workflow_id"], "mode": inputs["mode"],
                "run_id": run_id, "permit_sha256": inputs["permit_sha256"],
                "input_hashes": inputs["snapshots"].hashes(), "started_at_utc": started,
                "completed_at_utc": now(), "identity_comparisons": result.get("identity_comparisons"),
                "dispatches": result.get("dispatches", []), "passes": result.get("passes", []),
                "candidate": result.get("candidate"), "new_rows": result.get("new_rows", {
                    "events": [], "release": None}),
                **{k: result.get(k, False) for k in (
                    "commit_attempted", "commit_acknowledged", "rollback_confirmed",
                    "idle_confirmed", "closed", "worker_dead")},
                "worker_exitcode": result.get("worker_exitcode"),
                "code": code, "cleanup_code": result.get("cleanup_code"), "outcome": outcome,
                "historical_ledger_before_sha256": inputs["policy"]["historical_ledger_sha256"],
                "historical_ledger_after_sha256": ledger_after, "caveats": list(CAVEATS),
            }
            try:
                evidence_hash = custody.evidence(evidence)
            except BaseException:  # noqa: BLE001 -- A possible commit remains unknown.
                failure = "evidence-failed"
        if unreaped is None:
            try:
                custody.close()
            except BaseException:  # noqa: BLE001 -- Never disclose successful cleanup on interruption.
                failure = failure or "cleanup-failed"
        else:
            # Keep the original exclusion locked until actual worker death.
            import threading

            def release_after_death(process=unreaped, held=custody):
                process.join()
                if not process.is_alive():
                    held.close()
                    process.close()
            threading.Thread(target=release_after_death, daemon=True).start()
            failure = failure or "cleanup-failed"
    success = None
    if failure is None:
        try:
            success = PublicationOutcome(
                SUCCESSES[inputs["mode"]], phase=inputs["mode"], run_id=run_id,
                evidence_sha256=evidence_hash,
                candidate_sha256=digest(result["candidate"]) if result.get("candidate") else None,
                release_id=result.get("new_rows", {}).get("release", {}).get("release_id")
                if result.get("new_rows", {}).get("release") else None,
                catalog_bytes_sha256=result.get("new_rows", {}).get("release", {}).get("catalog_bytes_sha256")
                if result.get("new_rows", {}).get("release") else None,
                _catalog_bytes=bytes.fromhex(result["new_rows"]["release"]["catalog_bytes"])
                if inputs["mode"] == "inspect-release" else None)
            # Persistence and final cleanup can consume the remaining window.
            # Check after both, and after constructing detached private bytes.
            # Keep the exact durable evidence/hash; never rewrite its earlier
            # observations to manufacture successful disclosure or noncommit.
            check_window(inputs["permit"], inputs["owner"])
            check(time.monotonic() < deadline, "timeout")
        except BaseException as exc:  # noqa: BLE001 -- Suppress disclosure on expiry/cancellation.
            failure = failure_code(exc)
    if failure:
        possible_commit = result.get("commit_attempted", False)
        return PublicationOutcome(
            "unknown" if possible_commit else "failed" if run_id else "rejected",
            phase=inputs["mode"], run_id=run_id,
            code="commit-outcome-unknown" if possible_commit else failure,
            evidence_sha256=evidence_hash)
    return success
