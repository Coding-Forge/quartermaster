"""One fixed §19.7 disposition; no SQL, retry, permit issuance or generic unlock.

Operator entry: append_disposition(config_path=..., custody_directory=..., data=...).
The strict event's approval_reference is ``sha256:<raw review file hash>``.
The protected review file contains independent findings, retained original source
references and closure evidence. Native qualification is a separate protected
input, required at reservation of a new import, not evidence of old rollback.
"""

import ast

from demo_population import (
    ROOT, canonical, decode, exact, hash_value, now, read_artifact, require, sha, utc,
)
from demo_population_custody import EVIDENCE_LIMIT, Ledger, WRITING, read_private

FAILED_RUN = "b331aa37-ae85-4935-b048-e31dd4d85d8a"
FAILED_HASH = "39385689fa9f2a4acb467afb55fd801827c34268e4c46107d6a3ddded35125fa"
RECON_RUN = "b8e6aadc-1df9-4618-baa9-7a5fe0160046"
RECON_HASH = "6e959da9bcf303422381b8c566c09d797693dcf43f2c97de0f9df950b9ce9904"
CONFIG_HASH = "6c9e8ba0161ad4ef112fc93f6957c0f7ae46c0749e8474fe4d6360fe5e7ec10b"
TARGET_HASH = "1c86eaedb94512a0e0bdfe5923d7b60243e1e7eba0ac091284ea273b6d0e6d09"
OLD_ADAPTER_HASH = "c9065384c8f9e5f68c457845255d1fc74398dc1939f95f8a4db064c16ecbb0a3"
DELIVERY = ROOT / "ontology/.local/demo-population-run"
EVENT_FIELDS = (
    "failed_run_id failed_evidence_sha256 diagnosis_sha256 reconciliation_run_id "
    "reconciliation_evidence_sha256 expected_previous_record_sha256 "
    "approval_reference at_utc classification"
)


def protected_document(path, expected=None):
    raw = read_private(str(path), EVIDENCE_LIMIT)
    if expected is not None:
        require(sha(raw) == expected, "custody-invalid")
    return decode(raw, EVIDENCE_LIMIT), sha(raw)


def reference(item):
    exact(item, "path sha256", "custody-invalid")
    hash_value(item["sha256"], "custody-invalid")
    raw = read_private(item["path"], EVIDENCE_LIMIT)
    require(sha(raw) == item["sha256"], "custody-invalid")
    return raw


def retained(ledger, runs, run_id, expected):
    state = runs.get(run_id)
    require(state is not None and state["outcome"] is not None
            and state["pending"] is None, "custody-invalid")
    terminal = state["outcome"]
    require(terminal["evidence_sha256"] == expected, "custody-invalid")
    evidence, _ = protected_document(terminal["evidence_path"], expected)
    permit = state["reservation"]["permit"]
    require(evidence["permit"] == permit and evidence["config"] == ledger.config
            and evidence["outcome"] == terminal["outcome"]
            and evidence["code"] == terminal["code"]
            and permit["config_sha256"] == CONFIG_HASH
            and permit["target_evidence_sha256"] == TARGET_HASH, "custody-invalid")
    return state, evidence


def capture(item, kind, sql):
    require(item.get("kind") == kind and item.get("sql_sha256") == sha(sql.encode("utf-8"))
            and utc(item["started_at_utc"]) <= utc(item["completed_at_utc"]),
            "custody-invalid")


def review_failed_trace(failed, review, diagnosis_hash):
    exact(review, (
        "format reviewer_reference approval_reference original_sources closure_evidence "
        "failed_run_id failed_evidence_sha256 diagnosis_sha256 "
        "reconciliation_run_id reconciliation_evidence_sha256 "
        "complete_trace_reviewed original_source_confirmed "
        "no_business_dispatch_confirmed client_session_closed"), "custody-invalid")
    require(review["format"] == "i2-demo-disposition-review-v1"
            and review["failed_run_id"] == FAILED_RUN
            and review["failed_evidence_sha256"] == FAILED_HASH
            and review["diagnosis_sha256"] == diagnosis_hash
            and review["reconciliation_run_id"] == RECON_RUN
            and review["reconciliation_evidence_sha256"] == RECON_HASH
            and all(review[k] is True for k in (
                "complete_trace_reviewed", "original_source_confirmed",
                "no_business_dispatch_confirmed", "client_session_closed"))
            and all(type(review[k]) is str and 1 <= len(review[k]) <= 128
                    for k in ("reviewer_reference", "approval_reference")),
            "custody-invalid")
    reference(review["closure_evidence"])
    require(type(review["original_sources"]) is list
            and len(review["original_sources"]) == 2, "custody-invalid")
    sources = {}
    for item in review["original_sources"]:
        exact(item, "executed_path path sha256", "custody-invalid")
        require(item["executed_path"] not in sources, "custody-invalid")
        sources[item["executed_path"]] = reference(
            {"path": item["path"], "sha256": item["sha256"]})
    adapter_path = "ontology/adapters/demo_population_odbc.py"
    require(set(sources) == {adapter_path, "ontology/demo_population_operator.py"}
            and sha(sources[adapter_path]) == OLD_ADAPTER_HASH, "custody-invalid")
    # Read the retained original, never the corrected DML implementation.
    tree = ast.parse(sources[adapter_path])
    constants = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                 and n.targets[0].id in ("SESSION", "TRANSACTION_SQL")}
    require(len(failed["sessions"]) == 1, "custody-invalid")
    trace = failed["sessions"][0]
    require(len(trace) == 14, "custody-invalid")
    for item, sql in zip(trace[:9], constants["SESSION"], strict=True):
        capture(item, "execute", sql)
    require(trace[9].get("autocommit") is False
            and trace[9].get("driver_version", "").startswith("18.")
            and "msodbcsql" in trace[9].get("driver_name", ""), "custody-invalid")
    capture(trace[10], "execute", "SET XACT_ABORT ON")
    capture(trace[11], "execute", "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
    for item, count in zip(trace[12:], (1, 0), strict=True):
        capture(item, "query", constants["TRANSACTION_SQL"])
        require(item["rows"] == [{
            "transaction_count": count, "transaction_state": 1, "lock_timeout_ms": 15000,
            "xact_abort": 1, "isolation_level": 4,
        }], "custody-invalid")
    require(not failed["observations"] and failed["acknowledged_ddl"] == 0
            and not any(k in failed for k in (
                "write_bounds", "write_timestamp_utc", "written_rows")), "custody-invalid")


def validate_disposition(ledger, runs, data, previous_sha256):
    from adapters.operator_initialization_queries import QUERIES
    from demo_population_recovery import check_retained_objects, recovery_write

    exact(data, EVENT_FIELDS, "custody-invalid")
    require(data["failed_run_id"] == FAILED_RUN and data["failed_evidence_sha256"] == FAILED_HASH
            and data["reconciliation_run_id"] == RECON_RUN
            and data["reconciliation_evidence_sha256"] == RECON_HASH
            and data["classification"] == "no-business-dispatch"
            and data["expected_previous_record_sha256"] == previous_sha256,
            "custody-invalid")
    failed_state, failed = retained(ledger, runs, FAILED_RUN, FAILED_HASH)
    recon_state, recon = retained(ledger, runs, RECON_RUN, RECON_HASH)
    require(not failed_state["resolved"] and not failed_state["dispatched"]
            and not failed_state["events"]
            and failed["permit"]["mode"] == failed["permit"]["stage"] == "definitions"
            and failed["outcome"] == "unknown" and failed["code"] == "rollback-unconfirmed"
            and recon["permit"]["mode"] == "verify" and recon["permit"]["stage"] == "definitions"
            and recon["outcome"] == "not-applied" and recon["code"] == "readback-mismatch"
            and not recon_state["events"], "custody-invalid")
    require(any(r["sequence"] == 24 and r["kind"] == "reserve"
                and r["data"] == failed_state["reservation"] for r in ledger.records)
            and any(r["sequence"] == 25 and r["kind"] == "outcome"
                    and r["data"] == failed_state["outcome"] for r in ledger.records),
            "custody-invalid")
    for run_id, state in runs.items():
        if run_id == FAILED_RUN or state["resolved"]:
            continue
        if state["reservation"]["permit"]["mode"] in WRITING:
            result = state["outcome"]
            require(not state["pending"] and result is not None
                    and result["outcome"] in ("verified", "rolled-back", "not-applied"),
                    "target-latched")
    # Replay receives only states preceding this event, not later legitimate imports.
    later_runs = {r["data"]["permit"]["run_id"] for r in ledger.records
                  if r["sequence"] > 24 and r["kind"] == "reserve"}
    require(not any(run_id in later_runs and state["dispatched"]
                    and state["reservation"]["permit"]["mode"] in WRITING
                    for run_id, state in runs.items()), "target-latched")
    diagnosis, diagnosis_hash = protected_document(
        DELIVERY / "definitions-diagnosis.private.json", data["diagnosis_sha256"])
    require(diagnosis["failed_run_id"] == FAILED_RUN
            and diagnosis["failed_evidence_sha256"] == FAILED_HASH, "custody-invalid")
    review, review_hash = protected_document(DELIVERY / "definitions-disposition-review.private.json")
    require(data["approval_reference"] == "sha256:" + review_hash, "custody-invalid")
    review_failed_trace(failed, review, diagnosis_hash)
    recovered, recovery = recovery_write(ledger, runs)
    require(recovered["resolved"] and any(s["composite_verification"] for s in runs.values())
            and any(r["sequence"] == 23 and r["kind"] == "recovery-completion"
                    for r in ledger.records), "custody-invalid")
    require(len(recon["observations"]) == 1, "custody-invalid")
    observed = recon["observations"][0]
    baseline = recovery["observations"][-1]
    require(canonical(observed["schema"]) == canonical(baseline["schema"])
            and canonical(observed["tables"]) == canonical(baseline["tables"]),
            "readback-mismatch")
    check_retained_objects(observed["metadata"]["Q5"], recovery["retained_objects"])
    fresh = [t for session in recon["sessions"] for t in session
             if t.get("sql_sha256") == sha(QUERIES["Q14"].sql.encode("utf-8"))]
    require(len(fresh) == 1 and fresh[0]["rows"] == [{
        key: value for (key, _), value in zip(
            QUERIES["Q14"].columns, (0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0), strict=True)
    }] and utc(failed["completed_at_utc"]) <= utc(recon["started_at_utc"])
            <= utc(recon["completed_at_utc"]) <= utc(data["at_utc"]), "custody-invalid")
    failed_state["resolved"] = True
    failed_state["pre_dispatch_disposition"] = True


def require_native_probe(ledger):
    """Protected independent rollback qualification; no native calls here."""
    from adapters.demo_population_dml_odbc import ENTRY_SQL, TRANSACTION_SQL
    from adapters.demo_population_odbc import SESSION
    from adapters.operator_initialization_queries import QUERIES

    proof, _ = protected_document(DELIVERY / "definitions-native-transaction-probe.private.json")
    exact(proof, (
        "format disposition config_sha256 target_evidence_sha256 adapter_sha256 "
        "reviewer_reference started_at_utc completed_at_utc rollback_returned "
        "client_session_closed session_trace"), "custody-invalid")
    require(proof["format"] == "i2-demo-native-transaction-probe-v1"
            and proof["disposition"] == "passed" and proof["rollback_returned"] is True
            and proof["client_session_closed"] is True
            and proof["config_sha256"] == CONFIG_HASH
            and proof["target_evidence_sha256"] == TARGET_HASH
            and proof["adapter_sha256"] == sha(read_artifact(
                "ontology/adapters/demo_population_dml_odbc.py", {}))
            and type(proof["reviewer_reference"]) is str
            and 1 <= len(proof["reviewer_reference"]) <= 128
            and utc(proof["started_at_utc"]) <= utc(proof["completed_at_utc"]) <= utc(now()),
            "approval-denied")
    trace = proof["session_trace"]
    # Exact corrected path, including the parent's real autocommit Q14.
    # No old manual-entry trace, padding, omitted records or extra SQL.
    require(type(trace) is list and len(trace) == 18, "approval-denied")
    for index, item in enumerate(trace):
        if index == 10:
            exact(item, "driver_name driver_version autocommit", "approval-denied")
        else:
            exact(item, "kind sql_sha256 started_at_utc completed_at_utc" + (
                " columns rows" if item.get("kind") == "query" else ""), "approval-denied")
    for item, sql in zip(trace[:9], SESSION, strict=True):
        capture(item, "execute", sql)
    capture(trace[9], "query", QUERIES["Q14"].sql)
    require(trace[9]["columns"] == [key for key, _ in QUERIES["Q14"].columns]
            and trace[9]["rows"] == [{
                key: value for (key, _), value in zip(
                    QUERIES["Q14"].columns,
                    (0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0), strict=True)
            }], "approval-denied")
    require(trace[10].get("autocommit") is True
            and trace[10].get("driver_version", "").startswith("18.")
            and "msodbcsql" in trace[10].get("driver_name", ""), "approval-denied")
    for item, sql in zip(trace[11:13], (
            "SET XACT_ABORT ON", "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"), strict=True):
        capture(item, "execute", sql)
    entry_columns = [
        "transaction_count", "transaction_state", "lock_timeout_ms",
        "xact_abort", "implicit_transactions",
    ]
    for index in (13, 17):
        capture(trace[index], "query", ENTRY_SQL)
        require(trace[index]["columns"] == entry_columns and trace[index]["rows"] == [{
            "transaction_count": 0, "transaction_state": 0, "lock_timeout_ms": 15000,
            "xact_abort": 1, "implicit_transactions": 0,
        }], "approval-denied")
    capture(trace[14], "query",
            "SELECT extension_id FROM ontology_i2.DemoExtension WITH (UPDLOCK,HOLDLOCK)")
    capture(trace[15], "query",
            "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)")
    capture(trace[16], "query", TRANSACTION_SQL)
    require(trace[14]["columns"] == ["extension_id"]
            and trace[14]["rows"] == [{"extension_id": "i2-draft-demo-1"}]
            and trace[15]["columns"] == ["checkpoint"] and trace[15]["rows"] == []
            and trace[16]["columns"] == entry_columns + ["isolation_level"]
            and trace[16]["rows"] == [{
                "transaction_count": 1, "transaction_state": 1, "lock_timeout_ms": 15000,
                "xact_abort": 1, "implicit_transactions": 0, "isolation_level": 4,
            }], "approval-denied")
    times = [utc(item[key]) for item in trace if item.get("kind") in ("query", "execute")
             for key in ("started_at_utc", "completed_at_utc")]
    require(times == sorted(times) and utc(proof["started_at_utc"]) <= times[0]
            <= times[-1] <= utc(proof["completed_at_utc"]), "approval-denied")


def append_disposition(*, config_path, custody_directory, data):
    """Explicit local append only; caller supplies the exact current-tip event."""
    config, raw_hash = protected_document(config_path)
    require(raw_hash == CONFIG_HASH and config["target_evidence_sha256"] == TARGET_HASH,
            "config-invalid")
    protected_document(config["target_evidence_path"], TARGET_HASH)
    require(utc(data["at_utc"]) <= utc(now()), "approval-denied")
    with Ledger(config, custody_directory) as ledger:
        runs, _ = ledger._states()
        validate_disposition(ledger, runs, data, ledger.previous)
        ledger.append("pre-dispatch-disposition", data)
