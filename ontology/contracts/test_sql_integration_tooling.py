"""Independent §16 boundary tests; mock metadata is not authenticated evidence.

Only the existing test factory produces modeled observations.  The tooling
must neither run that factory nor execute SQL, fetch evidence, or persist it.
Hash expectations here use the published §16 encodings, not backend helpers.
Execution and review of this file belong to separate owners.
"""

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError, fields, is_dataclass, replace
import hashlib
import importlib
from io import StringIO
import json
import os
import subprocess
import sys
import traceback
import unittest
from unittest.mock import patch

from test_operational_records import GENERATION, OTHER_UID, ROOT, SCHEMA
from test_sql_repository import SqlFixture
from test_sql_validation_harness import Control, Factory
from operational_records import OperationalValidator
import sql_validation_harness as harness


CASES = (
    "tx03-baseline-control",
    "tx03-correction-control",
    "tx03-correction-audit",
    "tx03-correction-receipt",
    "tx04-append-old-generation",
    "tx05-unknown-published",
    "tx10-append-precommit-fence",
    "tx10-append-postcommit-fence",
)
MATRICES = ("TX03", "TX03", "TX03", "TX03", "TX04", "TX05", "TX10", "TX10")
BLOCKERS = (
    ("target-permit-required", "SQL/Sec/Ops/Data"),
    ("profile-identity-unqualified", "Operator/Identity/Network"),
    ("routines-enforcement-unqualified", "Backend/SQL/Sec"),
    ("authority-recovery-unqualified", "Sec/Ops"),
    ("formats-domain-history-unaccepted", "Data/Ops"),
    ("retention-custody-unaccepted", "Governance/Records/Ops"),
    ("human-acceptance-required", "SQL/Sec/Ops/Data"),
)
START = "2026-12-14T12:00:00Z"
NOW = "2026-12-14T12:01:00Z"
END = "2026-12-14T12:02:00Z"
HASH_A = "a" * 64
HASH_B = "b" * 64
SECRET = "SECRET-actor-policy-ticket-host-credential"
MIB = 1024 * 1024


def wire(value):
    """Test-only structural encoding; never invoke a production serializer."""
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: wire(getattr(value, field.name)) for field in fields(value)}
    if type(value) is tuple:
        return [wire(item) for item in value]
    if type(value) is dict:
        return {key: wire(item) for key, item in value.items()}
    if type(value) is list:
        return [wire(item) for item in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise AssertionError("unexpected test encoding type")


def canonical(value):
    return json.dumps(wire(value), sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def fingerprint(label, encoded):
    return hashlib.sha256(label.encode("ascii") + b"\0" + encoded).hexdigest()


def record_digest(label, value, digest_field):
    document = wire(value)
    del document[digest_field]
    return fingerprint(label, canonical(document))


class Untouchable:
    """Opt-out must not even truth-test, inspect or serialize a payload."""

    def __getattribute__(self, name):
        raise AssertionError("disabled payload inspected")

    def __bool__(self):
        raise AssertionError("disabled payload truth-tested")

    def __repr__(self):
        raise AssertionError("disabled payload represented")

    def __iter__(self):
        raise AssertionError("disabled payload iterated")


class SqlIntegrationToolingTests(SqlFixture, unittest.TestCase):
    _captured_observations = None

    @classmethod
    def setUpClass(cls):
        cls.tooling = importlib.import_module("sql_integration_tooling")

    def setUp(self):
        super().setUp()
        # Existing fixtures alone load schemas/artifacts. The boundary gets bytes.
        scenario = self.scenario

        def command(value):
            return {
                "expected_store_generation": value.expected_store_generation,
                "expected_revisions": value.expected_revisions,
                "request_id": value.request_id,
                "actor_ref": value.actor_ref,
                "reason": value.reason,
                "proposal": json.loads(value.proposal),
            }

        self.fixture_document = {
            "baseline": command(scenario.baseline),
            "correction": command(scenario.correction),
            "baseline_stamp": wire(scenario.baseline_stamp),
            "correction_stamp": wire(scenario.correction_stamp),
            "requires_record_uid": scenario.requires_record_uid,
            "evidence_record_uid": scenario.evidence_record_uid,
            "effective_at": scenario.effective_at,
        }
        self.selection_document = {
            "baseline": self.selection.document(),
            "correction": self.correction_selection.document(),
        }
        self.input = self.tooling.PreparationInput(
            fixture_bytes=canonical(self.fixture_document),
            selection_bytes=canonical(self.selection_document),
            retained_format=self.retained,
            validator=self.validator,
            artifact_bytes=(ROOT / "migrations/0001_i2_direct_dependency.sql").read_bytes(),
            manifest_bytes=(
                ROOT / "migrations/0001_i2_direct_dependency.manifest.json"
            ).read_bytes(),
            declared_code_revision_hash=HASH_A,
            declared_design_revision_hash=HASH_B,
            case_ids=CASES,
        )

    def prepare(self, **changes):
        return self.tooling.prepare_request(
            enabled=True, input=replace(self.input, **changes))

    def permit(self, prepared, **changes):
        return self.tooling.MockPreparationPermit(**{
            "scope": "mock-preparation-only",
            "request_digest": prepared.request_digest,
            "case_ids": CASES,
            "not_before": START,
            "expires_at": END,
            **changes,
        })

    def admitted(self):
        prepared = self.prepare()
        permit = self.permit(prepared)
        admission = self.tooling.admit_mock_request(
            enabled=True, prepared=prepared, permit=permit, now=NOW)
        return prepared, permit, admission

    def observations(self):
        # Capture once, serially, through the predecessor's public entry point and
        # its existing test-only factory. Retain detached immutable DTOs only.
        cls = type(self)
        if cls._captured_observations is None:
            captured = []
            for case in CASES:
                control = Control()
                factory = Factory(harness, self, control)
                value = harness.HarnessInput(
                    synthetic_only=True, case_id=case, scenario=self.scenario,
                    baseline_selection=self.selection,
                    correction_selection=self.correction_selection,
                    validator=self.validator, retained_format=self.retained)
                captured.append(harness.run_case(
                    value, factory=factory, control=control))
            cls._captured_observations = tuple(captured)
        return cls._captured_observations

    def entry(self, prepared, observation, disposition="BLOCKED",
              reason="executor-blocked", reference=HASH_B):
        return self.tooling.EvidenceEntry(
            observation=observation,
            link=self.tooling.EvidenceLink(
                case_id=observation.case_id,
                request_digest=prepared.request_digest,
                observation_digest=fingerprint(
                    "qm-sql-prep-observation-v1", canonical(observation)),
                executor_reference=reference),
            disposition=disposition, reason_code=reason)

    def entries(self, prepared, disposition="BLOCKED", reason="executor-blocked"):
        return tuple(self.entry(prepared, observation, disposition, reason)
                     for observation in self.observations())

    def bind(self, prepared, permit, admission, entries, **changes):
        return self.tooling.bind_mock_evidence(**{
            "enabled": True, "prepared": prepared, "permit": permit,
            "admission": admission, "now": NOW, "entries": entries, **changes,
        })

    def reject(self, code, function, **kwargs):
        with self.assertRaises(self.tooling.IntegrationToolingError) as caught:
            function(**kwargs)
        error = caught.exception
        self.assertEqual(error.code, code)
        self.assertEqual(error.args, (code,))
        self.assertEqual(str(error), code)
        self.assertNotIn(SECRET, "".join(traceback.format_exception(error)))
        return error

    def assert_readiness(self, readiness):
        self.assertEqual(wire(readiness), {
            "execution_permitted": False,
            "activation_permitted": False,
            "open_levels": ["Q", "S", "R", "H"],
            "blockers": [{"code": code, "owner": owner} for code, owner in BLOCKERS],
        })

    def assert_safe_frozen(self, value):
        self.assertTrue(is_dataclass(value))
        self.assertFalse(hasattr(value, "__dict__"))
        with self.assertRaises((FrozenInstanceError, AttributeError)):
            setattr(value, fields(value)[0].name, None)
        for field in fields(value):
            item = getattr(value, field.name)
            self.assertNotIsInstance(item, (bytes, bytearray, list, dict))
            if is_dataclass(item):
                self.assert_safe_frozen(item)
            elif type(item) is tuple:
                for member in item:
                    if is_dataclass(member):
                        self.assert_safe_frozen(member)
                    else:
                        self.assertIn(type(member), (str, int, bool, type(None)))
            else:
                self.assertIn(type(item), (str, int, bool, type(None)))

    def test_default_off_and_nonliteral_true_do_not_inspect_any_payload(self):
        bomb = Untouchable()
        calls = (
            (self.tooling.prepare_request, {"input": bomb}),
            (self.tooling.admit_mock_request,
             {"prepared": bomb, "permit": bomb, "now": bomb}),
            (self.tooling.bind_mock_evidence,
             {"prepared": bomb, "permit": bomb, "admission": bomb,
              "now": bomb, "entries": bomb}),
        )
        for function, payload in calls:
            self.assertEqual(wire(function()), {
                "mode": "disabled", "code": "integration-disabled"})
            for enabled in (False, None, 0, 1, "true", (), bomb):
                with self.subTest(call=function.__name__, enabled_type=type(enabled).__name__):
                    result = function(enabled=enabled, **payload)
                    self.assertIs(type(result), self.tooling.Disabled)
                    self.assertEqual(wire(result), {
                        "mode": "disabled", "code": "integration-disabled"})

    def test_prepared_exact_hashes_and_derived_identity_scope(self):
        prepared = self.prepare()
        baseline = self.fixture_document["baseline"]["proposal"]
        expected = {
            "mode": "mock-preparation-only",
            "contract": "sql-integration-preparation-v1",
            "case_ids": list(CASES),
            "fixture_hash": fingerprint("qm-sql-prep-fixture-v1", self.input.fixture_bytes),
            "selection_hash": fingerprint(
                "qm-sql-prep-selection-v1", self.input.selection_bytes),
            "artifact_hash": fingerprint("qm-sql-prep-artifact-v1", self.input.artifact_bytes),
            "manifest_hash": fingerprint("qm-sql-prep-manifest-v1", self.input.manifest_bytes),
            "retained_format_hash": fingerprint(
                "qm-sql-prep-retained-v1", self.retained.encoded()),
            "harness_retained_format_hash": hashlib.sha256(
                self.retained.encoded()).hexdigest(),
            "declared_code_revision_hash": HASH_A,
            "declared_design_revision_hash": HASH_B,
            "fingerprint_assurance": "supplied-bytes-and-declared-retained-validator",
            "identity_scope": {
                "generation": GENERATION,
                "namespace_uid": self.selection.namespace_uid,
                "use_case_uid": self.selection.use_case_uid,
                "binding_uid": self.selection.binding_uid,
                "catalog_version_uid": baseline["release"]["version_uid"],
                "record_uids": sorted(record["record_uid"] for record in baseline["records"]),
                "baseline_request_id": self.scenario.baseline.request_id,
                "correction_request_id": self.scenario.correction.request_id,
            },
        }
        expected["request_digest"] = fingerprint(
            "qm-sql-prep-request-v1", canonical(expected))
        self.assertEqual(wire(prepared), expected)
        self.assertNotEqual(prepared.retained_format_hash, prepared.harness_retained_format_hash)
        self.assertLessEqual(len(canonical(prepared)), 16384)
        self.assert_safe_frozen(prepared)

    def test_code_design_and_reader_hashes_are_bound_declarations_not_authentication(self):
        original = self.prepare()
        # There is no checkout/schema loader or authenticated issuer behind these.
        for changes in (
            {"declared_code_revision_hash": "c" * 64},
            {"declared_design_revision_hash": "d" * 64},
            {"retained_format": replace(self.retained, reader_hash="e" * 64)},
            {"retained_format": replace(self.retained, catalog_schema_hash="f" * 64)},
        ):
            with self.subTest(fields=tuple(changes)):
                changed = self.prepare(**changes)
                self.assertNotEqual(changed.request_digest, original.request_digest)
                self.assertEqual(
                    changed.fingerprint_assurance,
                    "supplied-bytes-and-declared-retained-validator")
                assessment = self.tooling.admit_mock_request(
                    enabled=True, prepared=changed, permit=self.permit(changed), now=NOW)
                self.assert_readiness(assessment.readiness)

    def test_exact_eight_case_tuple_rejects_partial_reordered_duplicate_and_tx06(self):
        for cases in ((), CASES[:-1], CASES[::-1], CASES + (CASES[0],),
                      (CASES[0],) * 8, CASES[:-1] + ("tx06-load",), list(CASES)):
            with self.subTest(cases=cases):
                self.reject("integration-input-invalid", self.tooling.prepare_request,
                            enabled=True, input=replace(self.input, case_ids=cases))

    def test_preparation_outer_types_hash_types_and_unknown_fields_are_strict(self):
        class DerivedInput(self.tooling.PreparationInput):
            pass

        for value in (None, {}, object(),
                      DerivedInput(**{field.name: getattr(self.input, field.name)
                                      for field in fields(self.input)})):
            self.reject("integration-input-invalid", self.tooling.prepare_request,
                        enabled=True, input=value)
        for name in ("declared_code_revision_hash", "declared_design_revision_hash"):
            for value in (None, True, 12, "A" * 64, "a" * 63, "g" * 64, SECRET):
                with self.subTest(field=name, value_type=type(value).__name__):
                    self.reject("integration-input-invalid", self.tooling.prepare_request,
                                enabled=True, input=replace(self.input, **{name: value}))
        with self.assertRaises(TypeError):
            self.tooling.PreparationInput(**{
                **{field.name: getattr(self.input, field.name) for field in fields(self.input)},
                "target": SECRET})
        with self.assertRaises(TypeError):
            self.tooling.prepare_request(enabled=True, input=self.input, live=True)
        with self.assertRaises(TypeError):
            self.tooling.prepare_request(True, self.input)

    def test_all_four_supplied_documents_are_nonempty_bounded_exact_bytes(self):
        for name in ("fixture_bytes", "selection_bytes", "artifact_bytes", "manifest_bytes"):
            for value in (None, "", bytearray(b"{}"), memoryview(b"{}"), b""):
                with self.subTest(field=name, value_type=type(value).__name__):
                    self.reject("integration-input-invalid", self.tooling.prepare_request,
                                enabled=True, input=replace(self.input, **{name: value}))
            self.reject("integration-capacity", self.tooling.prepare_request,
                        enabled=True, input=replace(self.input, **{name: b"x" * (MIB + 1)}))

    def test_fixture_and_selection_require_canonical_json_and_exact_members(self):
        for name in ("fixture_bytes", "selection_bytes"):
            original = getattr(self.input, name)
            for value in (original + b"\n", b"\xef\xbb\xbf" + original,
                          b'{"baseline":null,"baseline":null}', b"[]",
                          b'{"x":NaN}', b"\xff"):
                with self.subTest(field=name, form=value[:32]):
                    self.reject("integration-input-invalid", self.tooling.prepare_request,
                                enabled=True, input=replace(self.input, **{name: value}))
        for name, document in (("fixture_bytes", self.fixture_document),
                               ("selection_bytes", self.selection_document)):
            for changed in ({**document, "unexpected": SECRET},
                            {key: value for key, value in document.items() if key != "baseline"}):
                self.reject("integration-input-invalid", self.tooling.prepare_request,
                            enabled=True, input=replace(self.input, **{name: canonical(changed)}))

    def test_canonical_but_non_synthetic_metadata_stamps_and_selection_are_rejected(self):
        def fixture_change(section, field, value):
            document = json.loads(self.input.fixture_bytes)
            document[section][field] = value
            return canonical(document)

        invalid_fixtures = [
            fixture_change("baseline", "actor_ref", SECRET),
            fixture_change("correction", "reason", SECRET),
            fixture_change("baseline_stamp", "change_seq", True),
            fixture_change("correction_stamp", "change_seq", 26),
            fixture_change("baseline_stamp", "recorded_at", "2026-12-13T15:00:01Z"),
            canonical({**self.fixture_document, "effective_at": "2026-12-02T12:00:00Z"}),
        ]
        document = json.loads(self.input.fixture_bytes)
        document["baseline"]["proposal"]["release"]["document"]["is_synthetic"] = False
        invalid_fixtures.append(canonical(document))
        document = json.loads(self.input.fixture_bytes)
        document["correction"]["proposal"]["records"][0]["revision"] = 3
        invalid_fixtures.append(canonical(document))
        for fixture_bytes in invalid_fixtures:
            self.reject("integration-input-invalid", self.tooling.prepare_request,
                        enabled=True, input=replace(self.input, fixture_bytes=fixture_bytes))
        for section, field, value in (
            ("baseline", "expected_catalog_revision", True),
            ("baseline", "expected_assignment_revision", 1),
            ("baseline", "import_release", 1),
            ("correction", "expected_binding_revision", 2),
            ("correction", "use_case_uid", GENERATION),
            ("correction", "binding_uid", OTHER_UID),
        ):
            document = json.loads(self.input.selection_bytes)
            document[section][field] = value
            self.reject("integration-input-invalid", self.tooling.prepare_request,
                        enabled=True, input=replace(
                            self.input, selection_bytes=canonical(document)))

    def test_artifact_checks_actual_bytes_and_retained_schema_must_match_validator(self):
        for changes in (
            {"artifact_bytes": self.input.artifact_bytes + b"\n"},
            {"artifact_bytes": HASH_A.encode()},
            {"manifest_bytes": canonical({
                **json.loads(self.input.manifest_bytes), "execution_permitted": True})},
        ):
            self.reject("integration-artifact-invalid", self.tooling.prepare_request,
                        enabled=True, input=replace(self.input, **changes))
        for retained in (None, replace(self.retained, operational_schema_hash=HASH_A),
                         replace(self.retained, reader_hash="A" * 64),
                         replace(self.retained, format_id="live")):
            self.reject("integration-format-invalid", self.tooling.prepare_request,
                        enabled=True, input=replace(self.input, retained_format=retained))

    def test_validator_failure_is_a_fixed_error_without_exception_text_or_sink(self):
        def broken_catalog_check(document):
            raise RuntimeError(SECRET)

        validator = OperationalValidator(self.schema, SCHEMA, broken_catalog_check)
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            error = self.reject(
                "integration-input-invalid", self.tooling.prepare_request,
                enabled=True, input=replace(self.input, validator=validator))
        self.assertEqual((stdout.getvalue(), stderr.getvalue()), ("", ""))
        self.assertNotIn("payload", vars(error))

    def test_admission_hashes_missing_evidence_and_permanent_no_live_blockers(self):
        prepared, permit, admission = self.admitted()
        self.assertEqual(admission.request_digest, prepared.request_digest)
        self.assertEqual(admission.permit_digest, fingerprint(
            "qm-sql-prep-permit-v1", canonical(permit)))
        self.assertEqual(admission.admission_digest, record_digest(
            "qm-sql-prep-admission-v1", admission, "admission_digest"))
        self.assertEqual(admission.mode, "mock-preparation-only")
        self.assertEqual(admission.admitted_for, "local-evidence-preparation")
        self.assertEqual(admission.missing_evidence, CASES)
        self.assertEqual((admission.assessed_at, admission.not_before, admission.expires_at),
                         (NOW, START, END))
        self.assert_readiness(admission.readiness)
        self.assertLessEqual(len(canonical(admission)), 16384)
        self.assert_safe_frozen(admission)
        # Repeated use has no single-use ledger and is not an authenticated grant.
        self.assertEqual(admission, self.tooling.admit_mock_request(
            enabled=True, prepared=prepared, permit=permit, now=NOW))

    def test_permit_missing_malformed_mismatched_and_scope_are_distinct(self):
        prepared = self.prepare()
        self.reject("integration-permit-required", self.tooling.admit_mock_request,
                    enabled=True, prepared=prepared, now=NOW)
        for permit in ({}, object(), self.permit(prepared, scope="live-sql"),
                       self.permit(prepared, request_digest="A" * 64),
                       self.permit(prepared, case_ids=CASES[::-1]),
                       self.permit(prepared, not_before=END, expires_at=START),
                       self.permit(prepared, not_before=START, expires_at=START)):
            self.reject("integration-permit-invalid", self.tooling.admit_mock_request,
                        enabled=True, prepared=prepared, permit=permit, now=NOW)
        self.reject("integration-permit-mismatch", self.tooling.admit_mock_request,
                    enabled=True, prepared=prepared,
                    permit=self.permit(prepared, request_digest=HASH_A), now=NOW)

    def test_permit_utc_is_explicit_strict_and_window_is_half_open(self):
        prepared = self.prepare()
        permit = self.permit(prepared)
        for now in (START, NOW, "2026-12-14T12:01:59Z"):
            result = self.tooling.admit_mock_request(
                enabled=True, prepared=prepared, permit=permit, now=now)
            self.assertEqual(result.assessed_at, now)
        for now in ("2026-12-14T11:59:59Z", END, "2026-12-14T12:02:01Z"):
            self.reject("integration-permit-not-current", self.tooling.admit_mock_request,
                        enabled=True, prepared=prepared, permit=permit, now=now)
        for now in (None, True, 0, "2026-12-14T12:01:00+00:00",
                    "2026-12-14T12:01:00.000Z", "2026-12-14T12:01:60Z",
                    "2026-02-30T12:01:00Z", "2026-12-14T12:01:00", SECRET):
            self.reject("integration-input-invalid", self.tooling.admit_mock_request,
                        enabled=True, prepared=prepared, permit=permit, now=now)
        for field in ("not_before", "expires_at"):
            self.reject("integration-permit-invalid", self.tooling.admit_mock_request,
                        enabled=True, prepared=prepared,
                        permit=replace(permit, **{field: "2026-12-14T12:01:00+00:00"}),
                        now=NOW)

    def test_permit_and_explicit_now_error_precedence_matches_closed_taxonomy(self):
        prepared, permit, admission = self.admitted()
        # A malformed permit precedes a malformed caller-supplied instant.
        self.reject("integration-permit-invalid", self.tooling.admit_mock_request,
                    enabled=True, prepared=prepared,
                    permit=replace(permit, case_ids=CASES[::-1]), now=SECRET)
        # Once the permit shape is valid, explicit now syntax is checked before
        # request equality; an otherwise valid unequal digest is not identity.
        unequal = replace(permit, request_digest=HASH_A)
        self.reject("integration-input-invalid", self.tooling.admit_mock_request,
                    enabled=True, prepared=prepared, permit=unequal, now=SECRET)
        self.reject("integration-permit-mismatch", self.tooling.admit_mock_request,
                    enabled=True, prepared=prepared, permit=unequal, now=END)
        entries = self.entries(prepared)
        for now in (None, True, "2026-12-14T12:01:00+00:00"):
            self.reject("integration-input-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit,
                        admission=admission, now=now, entries=entries)

    def test_prepared_digest_is_revalidated_before_permit(self):
        prepared = self.prepare()
        for changes in ({"request_digest": HASH_A}, {"fixture_hash": HASH_A},
                        {"declared_design_revision_hash": HASH_A}):
            self.reject("integration-request-mismatch", self.tooling.admit_mock_request,
                        enabled=True, prepared=replace(prepared, **changes),
                        permit=None, now=NOW)

    def test_eight_factory_observations_bind_independent_hashes_and_safe_projections(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared, "PASS", "executor-pass")
        # Binding supplied observations must not run or re-run the harness.
        with patch.object(harness, "run_case", side_effect=AssertionError("not a runner")):
            bundle = self.bind(prepared, permit, admission, entries)
        self.assertEqual(bundle.mode, "mock-preparation-only")
        self.assertEqual(bundle.request_digest, prepared.request_digest)
        self.assertEqual(bundle.permit_digest, admission.permit_digest)
        self.assertEqual(bundle.admission_digest, admission.admission_digest)
        self.assertEqual(bundle.bound_at, NOW)
        self.assertEqual(bundle.provenance_assurance, "executor-reported-not-attested")
        self.assertEqual(tuple(case.case_id for case in bundle.cases), CASES)
        for index, (entry, actual) in enumerate(zip(entries, bundle.cases)):
            observation = entry.observation
            expected_steps = []
            for step in observation.steps:
                expected_steps.append({
                    "step_no": step.step_no, "selector": step.selector,
                    "outcome": step.outcome, "operation_code": step.operation_code,
                    "fault_status": step.fault_status,
                    "commit": wire(step.counters.commit),
                    "rollback": wire(step.counters.rollback),
                    "close": wire(step.counters.close),
                    "pre_digest": fingerprint(
                        "qm-sql-prep-snapshot-v1", canonical(step.pre.value)),
                    "boundary_digests": [
                        fingerprint("qm-sql-prep-snapshot-v1", canonical(boundary.image.value))
                        for boundary in step.boundaries],
                    "post_digest": fingerprint(
                        "qm-sql-prep-snapshot-v1", canonical(step.post.value)),
                    "result_digest": None if step.result is None else fingerprint(
                        "qm-sql-prep-result-v1", canonical(step.result)),
                })
            self.assertEqual(wire(actual), {
                "case_id": CASES[index], "matrix_id": MATRICES[index],
                "observation_digest": fingerprint(
                    "qm-sql-prep-observation-v1", canonical(observation)),
                "reported_harness_input_hash": observation.input_hash,
                "reported_executor_reference": HASH_B,
                "disposition": "PASS", "reason_code": "executor-pass",
                "completion": observation.completion,
                "evidence_code": observation.evidence_code, "cleanup": observation.cleanup,
                "evidence_availability": "available", "steps": expected_steps,
            })
        self.assertEqual(bundle.bundle_digest, record_digest(
            "qm-sql-prep-bundle-v1", bundle, "bundle_digest"))
        self.assert_readiness(bundle.readiness)
        self.assertLessEqual(len(canonical(bundle)), 65536)
        self.assertLessEqual(sum(len(canonical(entry.observation)) for entry in entries), 2097152)
        self.assertTrue(all(len(canonical(entry.observation)) <= 262144 for entry in entries))
        self.assert_safe_frozen(bundle)
        text = canonical(bundle).decode()
        for forbidden in (SECRET, "synthetic-author", "Synthetic baseline",
                          "proposal", "SELECT ", "INSERT INTO", "high-database",
                          "actor_ref", "validator", "fixture_bytes", "schema_hash"):
            self.assertNotIn(forbidden, text)

    def test_unknown_commit_remains_unknown_despite_pass_and_reported_receipt(self):
        prepared, permit, admission = self.admitted()
        bundle = self.bind(prepared, permit, admission,
                           self.entries(prepared, "PASS", "executor-pass"))
        unknown = bundle.cases[5]
        self.assertEqual(unknown.disposition, "PASS")
        self.assertEqual(tuple(step.selector for step in unknown.steps), ("B", "L"))
        self.assertEqual(unknown.steps[0].outcome, "raised")
        self.assertEqual(unknown.steps[0].operation_code, "commit-outcome-unknown")
        self.assertIsNone(unknown.steps[0].result_digest)
        self.assertEqual(unknown.steps[1].outcome, "returned")
        self.assertIsNotNone(unknown.steps[1].result_digest)
        self.assertEqual(bundle.cases[7].steps[-1].operation_code, "commit-outcome-unknown")
        self.assert_readiness(bundle.readiness)

    def test_missing_duplicate_extra_reordered_and_foreign_entries_fail_closed(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        for missing in (None, (), entries[:-1]):
            self.reject("integration-evidence-missing", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=missing)
        for invalid in (entries + (entries[0],), entries[::-1],
                        (entries[0],) * 8, list(entries),
                        ({},) + entries[1:]):
            self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=invalid)
        foreign = replace(entries[0].observation, case_id="tx04-inspect-old-generation")
        self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(self.entry(prepared, foreign),) + entries[1:])

    def test_exact_evidence_link_is_required_and_all_four_fields_are_bound(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        link = entries[0].link

        class DerivedLink(self.tooling.EvidenceLink):
            pass

        invalid_links = [
            wire(link),
            DerivedLink(**wire(link)),
            replace(link, case_id=CASES[1]),
            replace(link, request_digest=HASH_A),
            replace(link, observation_digest=HASH_A),
            replace(link, executor_reference="https://invalid.example/" + SECRET),
            replace(link, executor_reference="../" + SECRET),
            replace(link, executor_reference="A" * 64),
        ]
        for invalid in invalid_links:
            self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=(replace(entries[0], link=invalid),) + entries[1:])
        with self.assertRaises(TypeError):
            self.tooling.EvidenceLink(CASES[0], prepared.request_digest, HASH_A, HASH_B)
        with self.assertRaises(TypeError):
            self.tooling.EvidenceLink(case_id=CASES[0], request_digest=HASH_A,
                                      observation_digest=HASH_A)
        self.assertNotIn(SECRET, repr(replace(link, executor_reference=SECRET)))
        self.assertFalse(hasattr(link, "__dict__"))
        with self.assertRaises((FrozenInstanceError, AttributeError)):
            link.executor_reference = HASH_A

    def test_observation_hash_covers_nonprojected_detail_and_input_hash_is_only_reported(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        changed = replace(observation, input_hash="c" * 64)
        # A stale link must fail even though this field is not a request digest.
        self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(replace(entries[0], observation=changed),) + entries[1:])
        original = self.bind(prepared, permit, admission, entries)
        relinked = self.entry(prepared, changed, reference="d" * 64)
        result = self.bind(prepared, permit, admission, (relinked,) + entries[1:])
        self.assertEqual(result.cases[0].reported_harness_input_hash, "c" * 64)
        self.assertEqual(result.cases[0].reported_executor_reference, "d" * 64)
        self.assertNotEqual(result.cases[0].observation_digest,
                            original.cases[0].observation_digest)
        self.assertNotEqual(result.bundle_digest, original.bundle_digest)
        self.assertEqual(result.provenance_assurance, "executor-reported-not-attested")
        self.assert_readiness(result.readiness)
        # A well-shaped all-table hash is supplied safe content, not recomputed
        # physical-state evidence. It is not otherwise in the case projection.
        step = observation.steps[0]
        state = step.pre.value.committed
        table = replace(state.tables[0], hash="e" * 64)
        image = replace(step.pre.value, committed=replace(
            state, tables=(table,) + state.tables[1:]))
        changed = replace(observation, steps=(
            replace(step, pre=harness.Available(image)),) + observation.steps[1:])
        self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(replace(entries[0], observation=changed),) + entries[1:])
        rebound = self.bind(prepared, permit, admission,
                            (self.entry(prepared, changed),) + entries[1:])
        self.assertNotEqual(rebound.cases[0].steps[0].pre_digest,
                            original.cases[0].steps[0].pre_digest)

    def test_binding_rechecks_current_time_admission_integrity_and_permit_identity(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        self.reject("integration-permit-not-current", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=END, entries=entries)
        self.reject("integration-permit-not-current", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=START, entries=entries)
        self.reject("integration-request-mismatch", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit,
                    admission=replace(admission, admission_digest=HASH_A), now=NOW,
                    entries=entries)
        changed_permit = replace(permit, expires_at="2026-12-14T12:03:00Z")
        self.reject("integration-permit-mismatch", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=changed_permit,
                    admission=admission, now=NOW, entries=entries)

    def test_observation_shapes_vocabularies_counts_and_scope_are_strict(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        step = observation.steps[0]
        counter = step.counters
        invalid = [
            replace(observation, mode="live-sql"),
            replace(observation, matrix_id="TX05"),
            replace(observation, retained_format_hash=prepared.retained_format_hash),
            replace(observation, input_hash="A" * 64),
            replace(observation, steps=list(observation.steps)),
            replace(observation, steps=(replace(step, step_no=True),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, operation_code=SECRET),)
                    + observation.steps[1:]),
            replace(observation, steps=(replace(step, counters=replace(
                counter, sessions_opened=True)),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, counters=replace(
                counter, sessions_open_after=-1)),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, counters=replace(
                counter, suppressed_calls=9007199254740992)),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, counters=replace(
                counter, sql=counter.sql[::-1])),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, counters=replace(
                counter, ports=counter.ports[:-1])),) + observation.steps[1:]),
            replace(observation, steps=(replace(step, result=replace(
                step.result, request_id="00000000-0000-4000-8000-000000000099")),)
                    + observation.steps[1:]),
        ]
        image = step.pre.value
        table = replace(image.committed.tables[0], table=SECRET)
        bad_image = replace(image, committed=replace(
            image.committed, tables=(table,) + image.committed.tables[1:]))
        invalid.append(replace(observation, steps=(
            replace(step, pre=harness.Available(bad_image)),) + observation.steps[1:]))
        for changed in invalid:
            self.reject("integration-evidence-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=(self.entry(prepared, changed),) + entries[1:])

    def test_closed_disposition_reason_pairs_are_preserved_not_automatically_scored(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        for disposition, reason in (
            ("PASS", "executor-pass"), ("FAIL", "executor-fail"),
            ("NOT RUN", "executor-not-run"), ("N/A", "executor-not-applicable"),
            *[("BLOCKED", reason) for reason in (
                "executor-blocked", "evidence-incomplete", "capacity",
                "evidence-unavailable", "cleanup-uncertain", "fault-unreached")],
        ):
            changed = replace(entries[0], disposition=disposition, reason_code=reason)
            result = self.bind(prepared, permit, admission, (changed,) + entries[1:])
            self.assertEqual((result.cases[0].disposition, result.cases[0].reason_code),
                             (disposition, reason))
            self.assertEqual(tuple(case.case_id for case in result.cases), CASES)
            self.assert_readiness(result.readiness)
        for disposition, reason in (("pass", "executor-pass"), ("PASS", "executor-fail"),
                                    ("FAIL", "executor-pass"), ("BLOCKED", SECRET),
                                    ("N/A", "executor-not-run"), (True, "executor-pass")):
            self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=(replace(
                            entries[0], disposition=disposition, reason_code=reason),)
                        + entries[1:])

    def test_pass_requires_evidence_cleanup_complete_schedule_and_reached_fault(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        step = observation.steps[0]
        coherent_incomplete = [
            replace(observation, completion="cancelled", evidence_code="harness-cancelled"),
            replace(observation, completion="stopped",
                    evidence_code="harness-observation-unavailable"),
        ]
        for changed in coherent_incomplete:
            with self.subTest(mutation=changed.completion):
                self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                            enabled=True, prepared=prepared, permit=permit, admission=admission,
                            now=NOW, entries=(self.entry(
                                prepared, changed, "PASS", "executor-pass"),) + entries[1:])
        contradictory_evidence = [
            ("unknown-cleanup-without-error",
             replace(observation, cleanup="uncertain", cleanup_detail=replace(
                 observation.cleanup_detail, sessions_open_after=None))),
            ("raised-dispose-without-error",
             replace(observation, cleanup="uncertain", cleanup_detail=replace(
                 observation.cleanup_detail, dispose="raised"))),
            ("missing-final-inspection",
             replace(observation, steps=observation.steps[:1])),
            ("returned-without-result",
             replace(observation, steps=(
                 replace(step, result=None),) + observation.steps[1:])),
            ("unavailable-pre-without-error",
             replace(observation, steps=(replace(step, pre=harness.Unavailable(
                 "harness-observation-unavailable")),) + observation.steps[1:])),
        ]
        # Contradictory observations fail evidence validation first; an
        # executor's PASS or BLOCKED assertion cannot repair their headers.
        for mutation, changed in contradictory_evidence:
            for disposition, reason in (("PASS", "executor-pass"),
                                        ("BLOCKED", "evidence-incomplete")):
                with self.subTest(mutation=mutation, disposition=disposition):
                    self.reject("integration-evidence-invalid",
                                self.tooling.bind_mock_evidence, enabled=True,
                                prepared=prepared, permit=permit,
                                admission=admission, now=NOW, entries=(self.entry(
                                    prepared, changed, disposition, reason),) + entries[1:])
        # A nonzero unsupported count is admitted bounded reported content, not
        # a malformed scalar or an unavailable image/result. §16.5 separately
        # forbids executor PASS; a BLOCKED assertion cannot make it a success.
        unsupported = replace(observation, steps=(replace(step, counters=replace(
            step.counters, unsupported_statements=1)),) + observation.steps[1:])
        with self.subTest(mutation="unsupported-statements", disposition="PASS"):
            self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit, admission=admission,
                        now=NOW, entries=(self.entry(
                            prepared, unsupported, "PASS", "executor-pass"),) + entries[1:])
        with self.subTest(mutation="unsupported-statements", disposition="BLOCKED"):
            result = self.bind(prepared, permit, admission, (self.entry(
                prepared, unsupported, "BLOCKED", "executor-blocked"),) + entries[1:])
            self.assertEqual(result.cases[0].disposition, "BLOCKED")
            self.assertEqual(result.cases[0].observation_digest, fingerprint(
                "qm-sql-prep-observation-v1", canonical(unsupported)))
            self.assert_readiness(result.readiness)
        fault_observation = entries[2].observation
        for status in ("armed", "unreached", "invalid"):
            changed = replace(fault_observation, steps=tuple(
                replace(item, fault_status=status) if item.fault_status == "fired" else item
                for item in fault_observation.steps))
            with self.subTest(mutation="fault-status", status=status):
                self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                            enabled=True, prepared=prepared, permit=permit, admission=admission,
                            now=NOW, entries=entries[:2] + (
                                self.entry(prepared, changed, "PASS", "executor-pass"),)
                            + entries[3:])

    def test_capacity_terminal_and_cancelled_evidence_do_not_become_pass_or_empty_images(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        original = entries[0].observation
        step = original.steps[0]
        terminal = harness.StepTerminal(
            step_no=step.step_no, selector=step.selector, outcome=step.outcome,
            operation_code=step.operation_code,
            result_state="withheld" if step.outcome == "returned" else "none",
            commit=step.counters.commit, rollback=step.counters.rollback,
            close=step.counters.close, evidence="unavailable", fault_status=step.fault_status)
        capacity = harness.CapacityObservation(
            mode="mock-sql-only", case_id=CASES[0], matrix_id="TX03",
            input_hash=original.input_hash, retained_format_hash=original.retained_format_hash,
            completion="stopped", evidence_code="harness-capacity", cleanup=original.cleanup,
            cleanup_detail=original.cleanup_detail, steps=(terminal,))
        blocked = self.entry(prepared, capacity, "BLOCKED", "capacity")
        result = self.bind(prepared, permit, admission, (blocked,) + entries[1:])
        case = result.cases[0]
        self.assertEqual((case.completion, case.evidence_code, case.evidence_availability),
                         ("stopped", "harness-capacity", "unavailable"))
        self.assertEqual(len(case.steps), 1)
        projected = case.steps[0]
        self.assertEqual((projected.pre_digest, projected.post_digest, projected.result_digest),
                         (None, None, None))
        self.assertEqual(projected.boundary_digests, ())
        self.assertEqual(wire(projected.commit), wire(terminal.commit))
        self.assertEqual(wire(projected.rollback), wire(terminal.rollback))
        self.assertEqual(wire(projected.close), wire(terminal.close))
        self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(replace(
                        blocked, disposition="PASS", reason_code="executor-pass"),) + entries[1:])
        cancelled = replace(original, steps=(), stopped_steps=(),
                            completion="cancelled", evidence_code="harness-cancelled")
        result = self.bind(prepared, permit, admission, (
            self.entry(prepared, cancelled, "BLOCKED", "evidence-incomplete"),) + entries[1:])
        self.assertEqual(result.cases[0].completion, "cancelled")
        self.assertEqual(result.cases[0].steps, ())
        self.assertEqual(result.cases[0].evidence_availability, "unavailable")

    def test_unavailable_post_and_boundary_reject_pass_but_remain_unavailable_when_blocked(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        step = observation.steps[0]
        unavailable = harness.Unavailable("harness-observation-unavailable")
        # This control has a modeled commit boundary. Keep its label/call number
        # and all other available evidence rather than fabricating empty images.
        self.assertGreater(len(step.boundaries), 0)
        variants = (
            ("post", replace(step, post=unavailable)),
            ("boundary", replace(step, boundaries=(
                replace(step.boundaries[0], image=unavailable),) + step.boundaries[1:])),
        )
        for location, changed_step in variants:
            with self.subTest(location=location):
                contradictory = replace(observation, steps=(
                    changed_step,) + observation.steps[1:])
                for disposition, reason in (("PASS", "executor-pass"),
                                            ("BLOCKED", "evidence-unavailable")):
                    self.reject(
                        "integration-evidence-invalid", self.tooling.bind_mock_evidence,
                        enabled=True, prepared=prepared, permit=permit,
                        admission=admission, now=NOW, entries=(self.entry(
                            prepared, contradictory, disposition, reason),) + entries[1:])
                # The failed capture stops this case; no later inspection is
                # invented. Headers now honestly report unavailable evidence.
                changed = replace(
                    observation, steps=(changed_step,), completion="stopped",
                    evidence_code="harness-observation-unavailable")
                self.reject("integration-disposition-invalid",
                            self.tooling.bind_mock_evidence, enabled=True,
                            prepared=prepared, permit=permit, admission=admission,
                            now=NOW, entries=(self.entry(
                                prepared, changed, "PASS", "executor-pass"),) + entries[1:])
                result = self.bind(prepared, permit, admission, (self.entry(
                    prepared, changed, "BLOCKED", "evidence-unavailable"),) + entries[1:])
                case = result.cases[0]
                bound_step = case.steps[0]
                self.assertEqual(case.evidence_availability, "unavailable")
                self.assertEqual(case.disposition, "BLOCKED")
                self.assertEqual(bound_step.pre_digest, fingerprint(
                    "qm-sql-prep-snapshot-v1", canonical(step.pre.value)))
                self.assertEqual(bound_step.post_digest, None if location == "post"
                                 else fingerprint(
                                     "qm-sql-prep-snapshot-v1", canonical(step.post.value)))
                self.assertEqual(bound_step.boundary_digests, tuple(
                    fingerprint("qm-sql-prep-snapshot-v1", canonical(boundary.image.value))
                    for boundary in changed_step.boundaries
                    if boundary.image.availability == "available"))
                self.assertEqual(case.observation_digest, fingerprint(
                    "qm-sql-prep-observation-v1", canonical(changed)))
                self.assert_readiness(result.readiness)

    def test_stopped_step_slot_rejects_pass_and_is_merged_without_invented_images(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        last_step = observation.steps[-1]
        terminal = harness.StepTerminal(
            step_no=last_step.step_no, selector=last_step.selector,
            outcome="not-started", operation_code=None, result_state="none",
            commit=harness.Tally(), rollback=harness.Tally(), close=harness.Tally(),
            evidence="unavailable", fault_status="none")
        stopped = replace(
            observation, steps=observation.steps[:-1], stopped_steps=(terminal,),
            completion="stopped", evidence_code="harness-observation-unavailable")
        self.reject("integration-disposition-invalid", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(self.entry(
                        prepared, stopped, "PASS", "executor-pass"),) + entries[1:])
        result = self.bind(prepared, permit, admission, (self.entry(
            prepared, stopped, "BLOCKED", "evidence-incomplete"),) + entries[1:])
        case = result.cases[0]
        self.assertEqual(case.evidence_availability, "unavailable")
        self.assertEqual(case.completion, "stopped")
        self.assertEqual(tuple(item.step_no for item in case.steps),
                         tuple(item.step_no for item in observation.steps))
        projected = case.steps[-1]
        self.assertEqual(projected.step_no, terminal.step_no)
        self.assertEqual(projected.selector, terminal.selector)
        self.assertEqual(projected.outcome, "not-started")
        self.assertIsNone(projected.operation_code)
        self.assertIsNone(projected.pre_digest)
        self.assertIsNone(projected.post_digest)
        self.assertIsNone(projected.result_digest)
        self.assertEqual(projected.boundary_digests, ())
        for name in ("commit", "rollback", "close"):
            self.assertEqual(wire(getattr(projected, name)), wire(harness.Tally()))
        # Detailed evidence preceding the stopped slot stays content-bound.
        self.assertEqual(case.steps[0].pre_digest, fingerprint(
            "qm-sql-prep-snapshot-v1", canonical(observation.steps[0].pre.value)))
        self.assert_readiness(result.readiness)

    def test_raw_input_reprs_are_redacted_and_constructors_do_not_authenticate(self):
        prepared = self.prepare()
        raw = replace(self.input, fixture_bytes=SECRET.encode())
        link = self.tooling.EvidenceLink(
            case_id=SECRET, request_digest=SECRET,
            observation_digest=SECRET, executor_reference=SECRET)
        entry = self.tooling.EvidenceEntry(
            observation=SECRET, link=link, disposition=SECRET, reason_code=SECRET)
        # Inert construction is permitted; only enabled boundaries validate.
        for value in (raw, link, entry):
            self.assertNotIn(SECRET, repr(value))
            self.assertFalse(hasattr(value, "__dict__"))
            with self.assertRaises((FrozenInstanceError, AttributeError)):
                setattr(value, fields(value)[0].name, None)
        self.assertEqual(prepared.fingerprint_assurance,
                         "supplied-bytes-and-declared-retained-validator")

    def test_pass_rejects_raised_cleanup_delegates_despite_closed_complete_headers(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        # Audit failure has a real target rollback. A closed header cannot
        # override raised rollback/close/aborted delegate tallies.
        original = entries[2].observation
        target = original.steps[-1]
        self.assertEqual(original.completion, "complete")
        self.assertEqual(original.cleanup, "closed")
        self.assertGreater(target.counters.rollback.attempts, 0)
        self.assertGreater(target.counters.close.attempts, 0)
        failed = harness.Tally(attempts=1, returns=0, raises=1)
        variants = [
            ("rollback", replace(target.counters, rollback=failed)),
            ("close", replace(target.counters, close=failed)),
            ("cleanup-aborted", replace(target.counters, ports=tuple(
                replace(port, tally=failed)
                if (port.method, port.phase) == ("aborted", "cleanup") else port
                for port in target.counters.ports))),
        ]
        for delegate, counters in variants:
            with self.subTest(delegate=delegate):
                changed = replace(original, steps=(
                    *original.steps[:-1], replace(target, counters=counters)))
                for disposition, reason in (("PASS", "executor-pass"),
                                            ("BLOCKED", "cleanup-uncertain")):
                    self.reject("integration-evidence-invalid",
                                self.tooling.bind_mock_evidence, enabled=True,
                                prepared=prepared, permit=permit, admission=admission,
                                now=NOW, entries=entries[:2] + (
                                    self.entry(prepared, changed, disposition, reason),)
                                + entries[3:])
                cleanup_detail = original.cleanup_detail
                if delegate == "close":
                    counters = replace(counters, sessions_open_after=1)
                    cleanup_detail = replace(
                        cleanup_detail, sessions_open_after=1, extra_close="raised")
                coherent = replace(
                    changed, completion="stopped", cleanup="uncertain",
                    evidence_code="harness-cleanup-uncertain",
                    cleanup_detail=cleanup_detail,
                    steps=(*original.steps[:-1], replace(target, counters=counters)))
                self.reject("integration-disposition-invalid",
                            self.tooling.bind_mock_evidence, enabled=True,
                            prepared=prepared, permit=permit, admission=admission,
                            now=NOW, entries=entries[:2] + (
                                self.entry(prepared, coherent, "PASS", "executor-pass"),)
                            + entries[3:])
                result = self.bind(
                    prepared, permit, admission, entries[:2] + (
                        self.entry(prepared, coherent, "BLOCKED", "cleanup-uncertain"),)
                    + entries[3:])
                self.assertEqual(result.cases[2].completion, "stopped")
                self.assertEqual(result.cases[2].cleanup, "uncertain")
                self.assertEqual(result.cases[2].evidence_code, "harness-cleanup-uncertain")

    def test_pass_fault_witness_requires_selected_table_occurrence_and_lifecycle_order(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        original = entries[2].observation
        target = original.steps[-1]
        witnesses = tuple(event for event in target.events
                          if event.kind in ("reached", "fired"))
        self.assertEqual(tuple(event.kind for event in witnesses), ("reached", "fired"))
        self.assertTrue(all(event.table == "ChangeSet" and event.occurrence == 1
                            for event in witnesses))
        variants = (
            ("wrong-table", tuple(
                replace(event, table="MutationReceipt")
                if event.kind in ("reached", "fired") else event
                for event in target.events)),
            ("wrong-occurrence", tuple(
                replace(event, occurrence=2)
                if event.kind in ("reached", "fired") else event
                for event in target.events)),
            ("fired-before-reached", tuple(
                replace(event, kind={"reached": "fired", "fired": "reached"}[event.kind])
                if event.kind in ("reached", "fired") else event
                for event in target.events)),
        )
        for defect, events in variants:
            with self.subTest(defect=defect):
                # Preserve all images, results, matrix, counters and the fired
                # status. Only the public witness site/lifecycle is changed.
                changed = replace(original, steps=(
                    *original.steps[:-1], replace(target, events=events)))
                self.reject("integration-disposition-invalid",
                            self.tooling.bind_mock_evidence, enabled=True,
                            prepared=prepared, permit=permit, admission=admission,
                            now=NOW, entries=entries[:2] + (
                                self.entry(prepared, changed, "PASS", "executor-pass"),)
                            + entries[3:])

    def test_capacity_terminal_lifecycle_budgets_are_aggregated_across_all_slots(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        original = entries[0].observation

        def terminal(number, selector, commits, closes):
            return harness.StepTerminal(
                step_no=number, selector=selector, outcome="returned",
                operation_code=None, result_state="withheld",
                commit=harness.Tally(attempts=commits, returns=commits),
                rollback=harness.Tally(),
                close=harness.Tally(attempts=closes, returns=closes),
                evidence="unavailable", fault_status="none")

        def capacity(commits, closes):
            return harness.CapacityObservation(
                mode="mock-sql-only", case_id=CASES[0], matrix_id="TX03",
                input_hash=original.input_hash,
                retained_format_hash=original.retained_format_hash,
                completion="stopped", evidence_code="harness-capacity",
                cleanup=original.cleanup, cleanup_detail=original.cleanup_detail,
                steps=(terminal(1, "B", commits[0], closes[0]),
                       terminal(2, "I10", commits[1], closes[1])))

        # The 32 cleanup calls are reserved in addition to 4096 business calls,
        # not a fresh allowance for each terminal or each observation variant.
        at_limit = capacity((2048, 2048), (16, 16))
        result = self.bind(prepared, permit, admission, (self.entry(
            prepared, at_limit, "BLOCKED", "capacity"),) + entries[1:])
        self.assertEqual(sum(step.commit.attempts + step.close.attempts
                             for step in result.cases[0].steps), 4128)
        self.assertEqual(sum(step.close.attempts for step in result.cases[0].steps), 32)
        for defect, changed in (
            ("cleanup-33", capacity((0, 0), (16, 17))),
            ("all-calls-4129", capacity((2048, 2049), (16, 16))),
        ):
            with self.subTest(defect=defect):
                self.reject("integration-capacity", self.tooling.bind_mock_evidence,
                            enabled=True, prepared=prepared, permit=permit,
                            admission=admission, now=NOW, entries=(self.entry(
                                prepared, changed, "BLOCKED", "capacity"),) + entries[1:])

    def test_stopped_step_lifecycle_tallies_share_detailed_step_budgets(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        original = entries[0].observation
        first, last = original.steps
        self.assertGreater(first.counters.close.attempts, 0)
        for defect, commits, closes in (
            ("cleanup-in-stopped-slot", 0, 32),
            ("total-in-stopped-slot", 4096, 32),
        ):
            with self.subTest(defect=defect):
                stopped = harness.StepTerminal(
                    step_no=last.step_no, selector=last.selector, outcome="not-started",
                    operation_code=None, result_state="none",
                    commit=harness.Tally(attempts=commits, returns=commits),
                    rollback=harness.Tally(),
                    close=harness.Tally(attempts=closes, returns=closes),
                    evidence="unavailable", fault_status="none")
                changed = replace(
                    original, steps=(first,), stopped_steps=(stopped,),
                    completion="stopped", evidence_code="harness-capacity")
                self.reject("integration-capacity", self.tooling.bind_mock_evidence,
                            enabled=True, prepared=prepared, permit=permit,
                            admission=admission, now=NOW, entries=(self.entry(
                                prepared, changed, "BLOCKED", "capacity"),) + entries[1:])

    def test_observation_event_capacity_rejects_instead_of_truncating_into_pass(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        step = observation.steps[0]
        # A finite tuple crosses the published 512-event budget. No model,
        # observer, table interpreter or expected-state oracle is added here.
        events = tuple(harness.Event(
            step_no=step.step_no, ordinal=index + 1,
            kind="commit", edge="attempt", phase="precommit",
            table=None, occurrence=None) for index in range(513))
        changed = replace(observation, steps=(
            replace(step, events=events),) + observation.steps[1:])
        self.reject("integration-capacity", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(self.entry(
                        prepared, changed, "PASS", "executor-pass"),) + entries[1:])

    def test_encoded_observation_overflow_with_in_limit_structure_rejects_without_bundle(self):
        prepared, permit, admission = self.admitted()
        entries = self.entries(prepared)
        observation = entries[0].observation
        # §15 retains duplicate head rows, rather than overwriting them in a
        # map. All IDs, vocabularies and scalars below come from admitted safe
        # content; this is reported evidence, not a second state/hash oracle.
        source = observation.steps[-1].post.value.committed
        head = next(item for item in source.heads if item.table == "ManagedRecord")
        duplicate_count = 512
        heads = tuple(sorted(source.heads + (head,) * duplicate_count,
                             key=lambda item: (
                                 item.table, item.uid,
                                 -1 if item.revision is None else item.revision)))
        tables = tuple(replace(item, count=item.count + duplicate_count)
                       if item.table == head.table else item for item in source.tables)
        state = replace(source, heads=heads, tables=tables)
        image = harness.SnapshotSummary(
            committed=state, active=(harness.ActiveSummary(session_no=1, state=state),))
        self.assertLessEqual(2 * sum(item.count for item in state.tables), 2048)
        self.assertEqual(len(image.active), 1)
        changed = replace(observation, steps=tuple(
            replace(step, pre=harness.Available(image), post=harness.Available(image))
            for step in observation.steps))
        self.assertLessEqual(len(changed.steps) + len(changed.stopped_steps), 6)
        self.assertLessEqual(sum(len(step.events) for step in changed.steps), 512)
        self.assertTrue(all(len(step.boundaries) <= 2 for step in changed.steps))
        self.assertGreater(len(canonical(changed)), 262144)
        # Even with a correctly recomputed link and an explicitly BLOCKED
        # disposition, oversized supplied evidence cannot yield any bundle.
        self.reject("integration-capacity", self.tooling.bind_mock_evidence,
                    enabled=True, prepared=prepared, permit=permit, admission=admission,
                    now=NOW, entries=(self.entry(
                        prepared, changed, "BLOCKED", "capacity"),) + entries[1:])

    def test_domain_validation_does_not_swallow_process_termination(self):
        def interrupted(document):
            raise KeyboardInterrupt()

        validator = OperationalValidator(self.schema, SCHEMA, interrupted)
        with self.assertRaises(KeyboardInterrupt):
            self.tooling.prepare_request(
                enabled=True, input=replace(self.input, validator=validator))

    def test_enabled_library_has_no_execution_storage_environment_or_console_work(self):
        # Prepare observations before installing guards: only the independent
        # predecessor factory is allowed to perform modeled repository calls.
        observations = self.observations()
        stdout, stderr = StringIO(), StringIO()

        def deny(*args, **kwargs):
            raise AssertionError("integration tooling attempted forbidden work")

        with ExitStack() as stack:
            for target in (
                "builtins.open", "io.open", "pathlib.Path.read_bytes",
                "pathlib.Path.read_text", "os.getenv", "sqlite3.connect",
                "socket.socket", "socket.getaddrinfo",
                "operational_history.apply_group", "sql_repository.append_group",
                "sql_validation_harness.run_case",
                "subprocess.Popen", "subprocess.run", "subprocess.call",
                "subprocess.check_call", "subprocess.check_output",
            ):
                stack.enter_context(patch(target, side_effect=deny))
            for name in (
                "system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp",
                "execl", "execle", "execlp", "execlpe",
                "execv", "execve", "execvp", "execvpe",
                "spawnl", "spawnle", "spawnlp", "spawnlpe",
                "spawnv", "spawnve", "spawnvp", "spawnvpe",
            ):
                if hasattr(os, name):
                    stack.enter_context(patch.object(os, name, side_effect=deny))
            # Patch the mapping's class as well as getenv: references to the
            # original os.environ object and direct indexing/get/iteration
            # must fail, not merely look like an empty environment.
            for name in ("__getitem__", "__contains__", "__iter__", "__len__",
                         "get", "keys", "items", "values"):
                stack.enter_context(patch.object(type(os.environ), name, side_effect=deny))
            stack.enter_context(redirect_stdout(stdout))
            stack.enter_context(redirect_stderr(stderr))
            prepared, permit, admission = self.admitted()
            entries = tuple(self.entry(prepared, item) for item in observations)
            bundle = self.bind(prepared, permit, admission, entries)
        self.assertEqual((stdout.getvalue(), stderr.getvalue()), ("", ""))
        self.assert_readiness(bundle.readiness)
        self.assertEqual(self.client.sessions, [])
        self.assertEqual(self.client.events, [])

    def test_import_and_disabled_calls_are_inert_in_fresh_interpreter(self):
        script = """
import builtins, importlib, io, os, pathlib, socket, sqlite3, subprocess, sys
from unittest.mock import patch
from contextlib import ExitStack
def deny(*args, **kwargs):
    raise AssertionError('forbidden import/default work')
before = set(sys.modules)
with ExitStack() as stack:
    for target in ('builtins.open', 'io.open', 'pathlib.Path.read_bytes',
                   'pathlib.Path.read_text', 'os.getenv', 'socket.socket',
                   'socket.getaddrinfo', 'sqlite3.connect',
                   'subprocess.Popen', 'subprocess.run', 'subprocess.call',
                   'subprocess.check_call', 'subprocess.check_output'):
        stack.enter_context(patch(target, side_effect=deny))
    for name in ('system', 'popen', 'fork', 'forkpty', 'posix_spawn', 'posix_spawnp',
                 'execl', 'execle', 'execlp', 'execlpe',
                 'execv', 'execve', 'execvp', 'execvpe',
                 'spawnl', 'spawnle', 'spawnlp', 'spawnlpe',
                 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe'):
        if hasattr(os, name):
            stack.enter_context(patch.object(os, name, side_effect=deny))
    for name in ('__getitem__', '__contains__', '__iter__', '__len__',
                 'get', 'keys', 'items', 'values'):
        stack.enter_context(patch.object(type(os.environ), name, side_effect=deny))
    module = importlib.import_module('sql_integration_tooling')
    for function in (module.prepare_request, module.admit_mock_request,
                     module.bind_mock_evidence):
        result = function()
        assert result.mode == 'disabled'
        assert result.code == 'integration-disabled'
loaded = set(sys.modules) - before
for prefix in ('azure', 'msal', 'pyodbc', 'mssql', 'sqlalchemy', 'api',
               'local_api', 'publication', 'delegated_sql', 'validate'):
    assert not any(name == prefix or name.startswith(prefix + '.') for name in loaded)
"""
        result = subprocess.run(
            [sys.executable, "-B", "-c", script], cwd=ROOT,
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((result.stdout, result.stderr), ("", ""))


if __name__ == "__main__":
    unittest.main()
