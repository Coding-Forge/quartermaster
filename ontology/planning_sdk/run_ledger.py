"""Explicit-path local mock-run ledger; not authentication or a cloud spend service."""

from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3

from jsonschema import Draft202012Validator

from async_planning import MAX_INPUT_TOKENS, MAX_OUTPUT_TOKENS

SMOKE_CASE_IDS = ("known-supplier", "unknown-fixture-supplier", "metadata-without-program-access")
_REFERENCE = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z"}
_HASH = {"type": "string", "pattern": r"^[0-9a-f]{64}\Z"}
FAILURE_CODES = (
    "outcome-mismatch", "sdk-call-count-mismatch", "metadata-trace-mismatch", "evidence-access",
    "result-after-error", "invalid-result", "question-mismatch", "assignment-mismatch",
    "reported-count-mismatch", "plan-mismatch", "permit-invalid", "budget-exhausted", "pin-conflict",
    "input-mismatch", "dependency-failure", "timeout", "cancelled", "invalid-response", "refusal",
    "incomplete", "permission-denied", "qualification-failure", "ledger-failure", "unexpected-failure",
    "submission-sequence",
)


def _record(properties):
    return {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False,
    }


_EVIDENCE_VALIDATOR = Draft202012Validator(_record({
    "schema_version": {"const": "1.0.0"}, "mode": {"const": "mocked-qualification-run"},
    "run_id": _REFERENCE, "permit_sha256": _HASH, "qualification_sha256": _HASH, "assignment_sha256": _HASH,
    "corpus_ref": _REFERENCE, "status": {"enum": ["passed", "failed", "cancelled", "incomplete"]},
    "reserved_attempts": {"type": "integer", "minimum": 0, "maximum": 6},
    "reserved_input_tokens": {"type": "integer", "minimum": 0, "maximum": MAX_INPUT_TOKENS * 6},
    "reserved_output_tokens": {"type": "integer", "minimum": 0, "maximum": MAX_OUTPUT_TOKENS * 6},
    "live_model_quality_verified": {"const": False},
    "cases": {
        "type": "array", "maxItems": 3,
        "items": _record({
            "case_id": {"enum": list(SMOKE_CASE_IDS)}, "passed": {"type": "boolean"},
            "reserved_attempts": {"type": "integer", "minimum": 0, "maximum": 2},
            "metadata_tools": {
                "enum": [[], ["discover_sources"], ["discover_sources", "get_semantic_context"]],
            },
            "failure_codes": {"type": "array", "uniqueItems": True, "items": {"enum": list(FAILURE_CODES)}},
        }),
    },
    "not_run_case_ids": {"type": "array", "uniqueItems": True, "items": {"enum": list(SMOKE_CASE_IDS)}},
}))


class RunLedgerError(RuntimeError):
    pass


class QualificationRunLedger:
    def __init__(self, path):
        if str(path) == ":memory:":
            raise ValueError("A durable local ledger file is required.")
        self.path = Path(path)
        with self._transaction() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS qualification_runs (
                    run_id TEXT PRIMARY KEY,
                    permit_sha256 TEXT NOT NULL,
                    max_attempts INTEGER NOT NULL CHECK (max_attempts BETWEEN 1 AND 6),
                    reserved_attempts INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    report TEXT
                )
            """)

    @contextmanager
    def _transaction(self):
        try:
            with closing(sqlite3.connect(self.path, timeout=5)) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("BEGIN IMMEDIATE")
                try:
                    yield connection
                    connection.commit()
                except BaseException:
                    connection.rollback()
                    raise
        except sqlite3.Error:
            raise RunLedgerError("The local qualification ledger is unavailable; no retry.") from None

    def claim(self, run_id, permit_sha256, max_attempts):
        if (
            not Draft202012Validator(_REFERENCE).is_valid(run_id)
            or not Draft202012Validator(_HASH).is_valid(permit_sha256)
            or type(max_attempts) is not int or not 1 <= max_attempts <= 6
        ):
            raise RunLedgerError("Invalid local qualification run identity or budget.")
        with self._transaction() as connection:
            if connection.execute("SELECT 1 FROM qualification_runs WHERE run_id = ?", (run_id,)).fetchone():
                raise RunLedgerError("A qualification run ID is single-use, including incomplete runs.")
            connection.execute("""
                INSERT INTO qualification_runs (run_id, permit_sha256, max_attempts, status)
                VALUES (?, ?, ?, 'running')
            """, (run_id, permit_sha256, max_attempts))

    def reserve(self, run_id, permit_sha256):
        with self._transaction() as connection:
            updated = connection.execute("""
                UPDATE qualification_runs SET reserved_attempts = reserved_attempts + 1
                WHERE run_id = ? AND permit_sha256 = ? AND status = 'running'
                  AND reserved_attempts < max_attempts
            """, (run_id, permit_sha256))
            if updated.rowcount != 1:
                raise RunLedgerError("The qualification run is closed, mismatched or out of attempts.")
            return connection.execute(
                "SELECT reserved_attempts FROM qualification_runs WHERE run_id = ?", (run_id,),
            ).fetchone()["reserved_attempts"]

    def finish(self, report):
        try:
            encoded = json.dumps(report, allow_nan=False, sort_keys=True, separators=(",", ":"))
        except (ValueError, TypeError, RecursionError, UnicodeError):
            raise RunLedgerError("Invalid redacted qualification evidence.") from None
        if len(encoded.encode("utf-8")) > 64 * 1024 or not _EVIDENCE_VALIDATOR.is_valid(report):
            raise RunLedgerError("Invalid redacted qualification evidence.")
        if (
            sum(case["reserved_attempts"] for case in report["cases"]) != report["reserved_attempts"]
            or report["reserved_input_tokens"] != report["reserved_attempts"] * MAX_INPUT_TOKENS
            or report["reserved_output_tokens"] != report["reserved_attempts"] * MAX_OUTPUT_TOKENS
            or len({case["case_id"] for case in report["cases"]}) != len(report["cases"])
            or {case["case_id"] for case in report["cases"]}.intersection(report["not_run_case_ids"])
            or any(case["passed"] and (
                case["reserved_attempts"] != 2 or case["failure_codes"]
                or case["metadata_tools"] != ["discover_sources", "get_semantic_context"]
            ) for case in report["cases"])
            or report["status"] == "passed" and (
                not report["cases"] or report["not_run_case_ids"] or any(
                    not case["passed"] or case["failure_codes"] for case in report["cases"]
                )
            )
        ):
            raise RunLedgerError("Inconsistent redacted qualification evidence.")
        with self._transaction() as connection:
            updated = connection.execute("""
                UPDATE qualification_runs SET status = ?, report = ?
                WHERE run_id = ? AND permit_sha256 = ? AND status = 'running' AND reserved_attempts = ?
            """, (report["status"], encoded, report["run_id"], report["permit_sha256"], report["reserved_attempts"]))
            if updated.rowcount != 1:
                raise RunLedgerError("Qualification evidence does not match the open run.")

    def snapshot(self, run_id):
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM qualification_runs WHERE run_id = ?", (run_id,),
            ).fetchone()
            if row is None:
                raise RunLedgerError("The qualification run does not exist.")
            report = None
            if row["report"] is not None:
                try:
                    report = json.loads(row["report"])
                except (TypeError, ValueError):
                    raise RunLedgerError("The saved redacted qualification evidence is invalid.") from None
                if not _EVIDENCE_VALIDATOR.is_valid(report):
                    raise RunLedgerError("The saved redacted qualification evidence is invalid.")
            return {**dict(row), "report": report}
