"""Default-off, mock-only qualification run contract; no live runner, CLI or runtime wiring."""

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json

from jsonschema import Draft202012Validator, FormatChecker

from async_planning import (
    MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS, PlanningIncomplete, PlanningLimits, PlanningRefusal,
    PlanningResponseError, PlanningTransportError,
)
from local_catalog import CatalogAccess
from local_tools import TOOL_SCHEMAS
from planning_acceptance import corpus_reference, evaluate_acceptance, load_corpus
from planning_sdk.planning import plan_question_with_sdk
from planning_sdk.qualification import QualificationError, validate_qualification
from planning_sdk.run_ledger import (
    QualificationRunLedger, RunLedgerError, SMOKE_CASE_IDS, _HASH, _REFERENCE, _record,
)
from publication import WorkflowConflict


_TIMESTAMP = {"type": "string", "format": "date-time", "pattern": r"Z$"}
_PERMIT_VALIDATOR = Draft202012Validator(_record({
    "schema_version": {"const": "1.0.0"}, "scope": {"const": "local-mocked-qualification-run"},
    "status": {"enum": ["draft", "mock-authorized"]}, "run_id": _REFERENCE,
    "qualification_sha256": _HASH,
    "expected_assignment": TOOL_SCHEMAS["execute_query_plan"]["properties"]["expected_assignment"],
    "case_ids": {"type": "array", "minItems": 1, "maxItems": 3, "uniqueItems": True, "items": {"enum": list(SMOKE_CASE_IDS)}},
    "input_sha256": {
        "type": "object", "propertyNames": {"enum": list(SMOKE_CASE_IDS)},
        "additionalProperties": _record({"select_source": _HASH, "plan": _HASH}),
    },
    "max_attempts": {"type": "integer", "minimum": 1, "maximum": 6},
    "approval": {"oneOf": [
        {"type": "null"},
        _record({
            "not_before": _TIMESTAMP, "expires_at": _TIMESTAMP,
            "run_approval_ref": _REFERENCE, "synthetic_release_ref": _REFERENCE,
        }),
    ]},
}), format_checker=FormatChecker())


class RunPermitError(ValueError):
    pass


class RunStopped(PlanningTransportError):
    def __init__(self, code):
        self.code = code
        super().__init__("The mock qualification run stopped; no retry.")


def _utc_now():
    return datetime.now(timezone.utc)


def _json(value):
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise RunPermitError("A finite JSON-compatible mock permit or input is required.") from None
    if len(encoded) > 1024 * 1024:
        raise RunPermitError("The mock qualification input exceeds its size limit.")
    return encoded


def input_fingerprint(projected_input):
    return hashlib.sha256(_json(projected_input)).hexdigest()


def draft_mock_run_permit(
    qualification, *, run_id, expected_assignment, projected_inputs, case_ids=SMOKE_CASE_IDS, max_attempts=6,
):
    """Hash explicitly supplied dry-run projections; do not resolve, export or approve metadata."""
    _json(projected_inputs)
    if (
        not isinstance(case_ids, (list, tuple)) or any(not isinstance(case_id, str) for case_id in case_ids)
        or not isinstance(projected_inputs, dict) or set(projected_inputs) != set(case_ids)
    ):
        raise RunPermitError("Provide both dry-run stage inputs for exactly the selected smoke cases.")
    hashes = {}
    for case_id in case_ids:
        inputs = projected_inputs[case_id]
        if not isinstance(inputs, dict) or set(inputs) != {"select_source", "plan"}:
            raise RunPermitError("Both projected planning stages are required.")
        hashes[case_id] = {stage: input_fingerprint(data) for stage, data in inputs.items()}
    permit = {
        "schema_version": "1.0.0", "scope": "local-mocked-qualification-run", "status": "draft",
        "run_id": run_id, "qualification_sha256": input_fingerprint(qualification),
        "expected_assignment": deepcopy(expected_assignment), "case_ids": list(case_ids),
        "input_sha256": hashes, "max_attempts": max_attempts, "approval": None,
    }
    if not _PERMIT_VALIDATOR.is_valid(permit):
        raise RunPermitError("Invalid draft mock qualification permit.")
    return permit


def validate_mock_run_permit(permit, qualification):
    _json(permit)
    if not _PERMIT_VALIDATOR.is_valid(permit) or permit["status"] != "mock-authorized" or permit["approval"] is None:
        raise RunPermitError("An explicit mock-authorized permit is required; this cannot authorize live inference.")
    if (
        set(permit["input_sha256"]) != set(permit["case_ids"])
        or permit["qualification_sha256"] != input_fingerprint(qualification)
    ):
        raise RunPermitError("The mock permit does not match the qualification record or selected inputs.")
    if not isinstance(qualification, dict) or not isinstance(qualification.get("review"), dict):
        raise RunPermitError("A mock qualification review is required.")
    try:
        now = _utc_now()
        approval = permit["approval"]
        if not datetime.fromisoformat(approval["not_before"]) <= now < datetime.fromisoformat(approval["expires_at"]):
            raise RunPermitError("The mock qualification permit is not currently valid.")
        if datetime.fromisoformat(approval["expires_at"]) > datetime.fromisoformat(qualification["review"]["expires_at"]):
            raise RunPermitError("A mock run permit cannot outlive its qualification review.")
    except (KeyError, TypeError, ValueError):
        raise RunPermitError("The mock permit and qualification review require a current bounded UTC window.") from None


def _error_code(error):
    if isinstance(error, RunStopped):
        return error.code
    for kind, code in (
        (RunPermitError, "permit-invalid"), (RunLedgerError, "ledger-failure"),
        (QualificationError, "qualification-failure"), (PlanningRefusal, "refusal"),
        (PlanningIncomplete, "incomplete"), (PlanningResponseError, "invalid-response"),
        (PlanningTransportError, "dependency-failure"), (WorkflowConflict, "pin-conflict"),
        (PermissionError, "permission-denied"), (TimeoutError, "timeout"), (asyncio.CancelledError, "cancelled"),
    ):
        if isinstance(error, kind):
            return code
    return "unexpected-failure"


async def run_mock_qualification(
    store, actor, access, *, permit=None, qualification=None, qualification_target=None, ledger=None,
    settings=None, credential_factory=None, count_tokens=None, limits=None, enabled=False,
):
    if type(enabled) is not bool or not enabled:
        raise RunPermitError("Mock qualification runs are disabled; explicit opt-in is required.")
    if not isinstance(ledger, QualificationRunLedger) or not callable(credential_factory) or not callable(count_tokens):
        raise RunPermitError("An explicit durable ledger, credential factory and token counter are required.")
    if not isinstance(access, CatalogAccess):
        raise RunPermitError("Trusted local metadata policy is required.")
    limits = PlanningLimits() if limits is None else limits
    validate_qualification(qualification, settings, qualification_target, limits=limits)
    validate_mock_run_permit(permit, qualification)
    permit, qualification, qualification_target = deepcopy((permit, qualification, qualification_target))
    try:
        separate_ledger = not ledger.path.samefile(store.path)
    except OSError:
        raise RunPermitError("A separate available local qualification ledger is required.") from None
    if not separate_ledger:
        raise RunPermitError("The qualification ledger must be separate from the publication database.")
    corpus = load_corpus()
    cases = {case["id"]: case for case in corpus["cases"]}
    reference = corpus_reference(corpus)
    expected_assignment = permit["expected_assignment"]
    run_id, permit_sha256 = permit["run_id"], input_fingerprint(permit)
    report = {
        "schema_version": "1.0.0", "mode": "mocked-qualification-run", "run_id": run_id,
        "permit_sha256": permit_sha256, "qualification_sha256": permit["qualification_sha256"],
        "assignment_sha256": input_fingerprint(expected_assignment), "corpus_ref": reference,
        "status": "incomplete", "reserved_attempts": 0, "reserved_input_tokens": 0, "reserved_output_tokens": 0,
        "live_model_quality_verified": False, "cases": [], "not_run_case_ids": list(permit["case_ids"]),
    }

    def check():
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError("The mock qualification run deadline expired.")
        try:
            validate_mock_run_permit(permit, qualification)
        except RunPermitError:
            raise RunStopped("permit-invalid") from None
        try:
            resolved = store.resolve_assignment(actor, expected_assignment["use_case_id"])
        except (WorkflowConflict, PermissionError) as caught:
            raise RunStopped(_error_code(caught)) from None
        current = {
            "use_case_id": resolved["use_case_id"], "revision": resolved["assignment_revision"],
            "catalog_id": resolved["catalog"]["catalog_id"], "catalog_version": resolved["catalog"]["catalog_version"],
        }
        if current != expected_assignment:
            raise RunStopped("pin-conflict")

    ledger.claim(run_id, permit_sha256, permit["max_attempts"])
    deadline = asyncio.get_running_loop().time() + (
        datetime.fromisoformat(permit["approval"]["expires_at"]) - _utc_now()
    ).total_seconds()
    cancelled = None
    try:
        async with asyncio.timeout_at(deadline):
            for case_id in permit["case_ids"]:
                case = cases[case_id]
                evidence = {"case_id": case_id, "passed": False, "reserved_attempts": 0, "metadata_tools": [], "failure_codes": []}
                report["cases"].append(evidence)
                report["not_run_case_ids"].remove(case_id)
                result, error = None, None

                def observe_metadata(name):
                    check()
                    trace = [*evidence["metadata_tools"], name]
                    if trace != ["discover_sources", "get_semantic_context"][:len(trace)] or len(trace) > 2:
                        raise RunStopped("metadata-trace-mismatch")
                    evidence["metadata_tools"].append(name)

                def before_submit(stage, arguments):
                    check()
                    if evidence["reserved_attempts"] >= 2 or stage != ("select_source", "plan")[evidence["reserved_attempts"]]:
                        raise RunStopped("submission-sequence")
                    if input_fingerprint(json.loads(arguments["input"])) != permit["input_sha256"][case_id][stage]:
                        raise RunStopped("input-mismatch")
                    if report["reserved_attempts"] >= permit["max_attempts"]:
                        raise RunStopped("budget-exhausted")
                    try:
                        ledger.reserve(run_id, permit_sha256)
                    except RunLedgerError:
                        raise RunStopped("ledger-failure") from None
                    evidence["reserved_attempts"] += 1
                    report["reserved_attempts"] += 1
                    report["reserved_input_tokens"] += MAX_INPUT_TOKENS
                    report["reserved_output_tokens"] += MAX_OUTPUT_TOKENS
                    check()

                try:
                    check()
                    case_access = CatalogAccess(access.metadata_policy_refs, access.source_ids, frozenset()) if (
                        case_id == "metadata-without-program-access"
                    ) else access
                    result = await plan_question_with_sdk(
                        store, actor, case_access, use_case_id=expected_assignment["use_case_id"], question=case["question"],
                        settings=settings, credential_factory=credential_factory, count_tokens=count_tokens, limits=limits,
                        qualification=qualification, qualification_target=qualification_target,
                        before_submit=before_submit, observe_metadata=observe_metadata,
                    )
                    check()
                except asyncio.CancelledError:
                    evidence["failure_codes"] = ["cancelled"]
                    raise
                except Exception as caught:
                    error = _error_code(caught)
                    evidence["failure_codes"] = [error]
                    result = None
                single = {**corpus, "cases": [case]}
                score = evaluate_acceptance(single, {
                    "schema_version": "1.0.0", "mode": "mocked-sdk-replay", "corpus_ref": corpus_reference(single),
                    "cases": [{
                        "case_id": case_id, "result": result,
                        "error": error if error in (
                            "permission-denied", "pin-conflict", "refusal", "incomplete", "invalid-response",
                            "dependency-failure", "timeout", "cancelled", "qualification-failure", "unexpected-failure",
                        ) else "unexpected-failure" if error is not None else None,
                        "expected_assignment": expected_assignment, "sdk_calls": evidence["reserved_attempts"],
                        "tool_names": evidence["metadata_tools"], "evidence_calls": 0,
                    }],
                })["cases"][0]
                evidence["passed"] = score["passed"] and error is None
                evidence["failure_codes"] = list(dict.fromkeys([*evidence["failure_codes"], *score["failure_codes"]]))
                if not evidence["passed"]:
                    report["status"] = "failed"
                    break
            else:
                validate_qualification(qualification, settings, qualification_target, limits=limits)
                check()
                report["status"] = "passed"
    except asyncio.CancelledError as caught:
        report["status"], cancelled = "cancelled", caught
    except Exception as caught:
        report["status"] = "failed"
        if report["cases"]:
            report["cases"][-1]["passed"] = False
            report["cases"][-1]["failure_codes"] = [_error_code(caught)]
    try:
        ledger.finish(report)
    except RunLedgerError:
        if cancelled is None:
            raise
        cancelled.add_note("Redacted evidence could not be saved; the existing run ID must not be reused.")
    if cancelled is not None:
        raise cancelled
    return report
