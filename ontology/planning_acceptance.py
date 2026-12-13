"""Score explicit synthetic replay observations locally; never invoke a planner or execute evidence."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from contracts.validate import unique_json_keys
from local_tools import TOOL_SCHEMAS


ROOT = Path(__file__).resolve().parent
CORPUS_PATH = ROOT / "contracts/fixtures/planning-acceptance.corpus.json"
_MAX_JSON_BYTES = 1024 * 1024
_CORPUS_VALIDATOR = Draft202012Validator(json.loads(
    (ROOT / "contracts/planning-acceptance.schema.json").read_text(encoding="utf-8"),
))
_ERROR_CODES = (
    "permission-denied", "pin-conflict", "refusal", "incomplete", "invalid-response",
    "dependency-failure", "timeout", "cancelled", "qualification-failure", "unexpected-failure",
)


def _record(properties):
    return {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False,
    }


_ASSIGNMENT = deepcopy(TOOL_SCHEMAS["execute_query_plan"]["properties"]["expected_assignment"])
_COUNT = {"type": "integer", "minimum": 0, "maximum": 1000}
_OBSERVATIONS_VALIDATOR = Draft202012Validator(_record({
    "schema_version": {"const": "1.0.0"}, "mode": {"const": "mocked-sdk-replay"},
    "corpus_ref": {"type": "string", "maxLength": 128},
    "cases": {
        "type": "array", "minItems": 1, "maxItems": 100,
        "items": _record({
            "case_id": {"type": "string", "maxLength": 64},
            "result": {"type": ["object", "null"]},
            "error": {"enum": [None, *_ERROR_CODES]},
            "expected_assignment": _ASSIGNMENT,
            "sdk_calls": _COUNT,
            "tool_names": {"type": "array", "maxItems": 100, "items": {"type": "string", "maxLength": 128}},
            "evidence_calls": _COUNT,
        }),
    },
}))
_RESULT_FIELDS = {
    "mode": {"const": "government-sdk-planning-prototype"},
    "question": {"type": "string", "minLength": 1, "maxLength": 2000},
    "assignment": _ASSIGNMENT,
    "planner_calls": {"type": "integer", "minimum": 0, "maximum": 2},
    "metadata_tool_calls": {"type": "integer", "minimum": 0, "maximum": 2},
    "evidence_executed": {"const": False},
}
_RESULT_VALIDATOR = Draft202012Validator({"oneOf": [
    _record({
        **_RESULT_FIELDS, "status": {"const": "planned"}, "plan": TOOL_SCHEMAS["execute_query_plan"],
    }),
    _record({
        **_RESULT_FIELDS, "status": {"enum": ["clarification", "unsupported"]},
        "planner_message": {"type": "string", "minLength": 1, "maxLength": 1000, "pattern": r"\S"},
    }),
]})


class AcceptanceError(ValueError):
    pass


def _json(value):
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise AcceptanceError("Acceptance inputs must contain finite JSON only.") from None
    if len(encoded) > _MAX_JSON_BYTES:
        raise AcceptanceError("The offline acceptance input exceeds its size limit.")
    return encoded


def load_acceptance_json(path):
    try:
        with Path(path).open("rb") as stream:
            encoded = stream.read(_MAX_JSON_BYTES + 1)
        if len(encoded) > _MAX_JSON_BYTES:
            raise ValueError
        document = json.loads(encoded, object_pairs_hook=unique_json_keys)
        _json(document)
        return document
    except (OSError, ValueError, TypeError, RecursionError, UnicodeError):
        raise AcceptanceError("Invalid or unavailable offline acceptance JSON.") from None


def validate_corpus(corpus):
    _json(corpus)
    if not _CORPUS_VALIDATOR.is_valid(corpus):
        raise AcceptanceError("Invalid proposed synthetic acceptance corpus.")
    identities = [case["id"] for case in corpus["cases"]]
    if len(set(identities)) != len(identities):
        raise AcceptanceError("Acceptance case identifiers must be unique.")
    for case in corpus["cases"]:
        expected = case["expected"]
        if (expected["outcome"] == "planned") != (expected["plan"] is not None):
            raise AcceptanceError("Only a planned expectation may contain plan arguments.")
    return corpus


def load_corpus(path=CORPUS_PATH):
    return validate_corpus(load_acceptance_json(path))


def corpus_reference(corpus):
    validate_corpus(corpus)
    return f"{corpus['corpus_id']}:{corpus['version']}:{hashlib.sha256(_json(corpus)).hexdigest()}"


def evaluate_acceptance(corpus, observations):
    """Compare complete replay results with proposed expectations; report codes, never raw outputs."""
    reference = corpus_reference(corpus)
    _json(observations)
    if not _OBSERVATIONS_VALIDATOR.is_valid(observations) or observations["corpus_ref"] != reference:
        raise AcceptanceError("Invalid replay observations or mismatched corpus reference.")
    indexed = {record["case_id"]: record for record in observations["cases"]}
    if len(indexed) != len(observations["cases"]) or set(indexed) != {case["id"] for case in corpus["cases"]}:
        raise AcceptanceError("Observations must cover every corpus case exactly once.")
    scores = []
    for case in corpus["cases"]:
        observed, expected = indexed[case["id"]], case["expected"]
        result, error = observed["result"], observed["error"]
        failures = []
        outcome = error if error is not None else result.get("status") if isinstance(result, dict) else None
        if outcome != expected["outcome"]:
            failures.append("outcome-mismatch")
        if observed["sdk_calls"] != expected["sdk_calls"]:
            failures.append("sdk-call-count-mismatch")
        if observed["tool_names"] != expected["metadata_tools"]:
            failures.append("metadata-trace-mismatch")
        if observed["evidence_calls"] != 0:
            failures.append("evidence-access")
        if error is not None:
            if result is not None:
                failures.append("result-after-error")
        elif not _RESULT_VALIDATOR.is_valid(result):
            failures.append("invalid-result")
        else:
            if result["question"] != case["question"]:
                failures.append("question-mismatch")
            if result["assignment"] != observed["expected_assignment"]:
                failures.append("assignment-mismatch")
            if result["planner_calls"] != observed["sdk_calls"] or result["metadata_tool_calls"] != len(observed["tool_names"]):
                failures.append("reported-count-mismatch")
            if result["status"] == "planned":
                if result["plan"] != {**(expected["plan"] or {}), "expected_assignment": observed["expected_assignment"]}:
                    failures.append("plan-mismatch")
        scores.append({"case_id": case["id"], "passed": not failures, "failure_codes": failures})
    passed = sum(score["passed"] for score in scores)
    return {
        "schema_version": "1.0.0", "mode": "offline-synthetic-acceptance",
        "corpus_ref": reference, "review_status": corpus["review_status"],
        "live_model_quality_verified": False, "total": len(scores),
        "passed": passed, "failed": len(scores) - passed, "cases": scores,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path, help="Explicit mocked replay observations JSON")
    parser.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    args = parser.parse_args()
    try:
        report = evaluate_acceptance(load_corpus(args.corpus), load_acceptance_json(args.observations))
    except AcceptanceError:
        parser.exit(2, "Invalid offline acceptance inputs; no report produced.\n")
    print(json.dumps(report, indent=2))
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
