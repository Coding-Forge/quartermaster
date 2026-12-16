"""One exact-state completion, not a generic resume/unlock or recovery service.

Native PARSEONLY coverage is unsupported here: nonexecution through this driver
has not been qualified. This fixed limitation and the exact uncovered SQL hashes
are recorded durably before dispatch and must be reviewed before issuing the
specific recovery permit. No parse attempt or execution fallback is performed.
"""

from asyncio import CancelledError
import time

from demo_population import (
    ROOT, EXTENSION, MANIFESTS, ORIGINAL_MANIFEST, ORIGINAL_SQL, RECOVERY_MANIFEST,
    RECOVERY_STAGE, SQL, DemoError, canonical, decode, digest, exact, expected_rows,
    load_bundle, now, projection, read_artifact, require, sha, utc, uuid,
)

FAILED_RUN = "28e5b742-1af1-47be-a5ef-b7eb6cd35309"
OLD_SQL_HASH = "827d4c38e233f8be53530cfaa05eea3ecd9a1be5878ae28cd995b39b315d13fb"
OLD_MANIFEST_HASH = "9c5bb4cc7c4a0d5b1b5898dd69540a1f9b20d31d3acebe33f868868ac584c541"
RETAINED = {
    "failed_evidence_sha256": (
        "ontology/.local/demo-population-run/evidence/migrate/" + FAILED_RUN + ".json",
        "439c1c91c477cdbee161b4c45d1472ead624ad1e6d839823833fa536be1c446e"),
    "diagnosis_sha256": (
        "ontology/.local/demo-population-run/diagnosis.private.json",
        "867f44636f757e625d9ff859f0dec1f964edaf4d86b2cf24e803d06b564cbf64"),
    "reconciliation_sha256": (
        "ontology/.local/demo-population-run/reconciliation.private.json",
        "ef6650d800ef25b0c62da4a2f216236933b606893a36ae97ce3bb7c4ab288f53"),
}
COMPLETION_FIELDS = (
    "failed_run_id failed_evidence_sha256 recovery_run_id recovery_evidence_sha256 "
    "verification_run_id verification_evidence_sha256 recovery_manifest_sha256 at_utc"
)


def load_recovery_bundle(base=None):
    from demo_population_registry import MANIFEST_SHA256

    base = base or load_bundle(str(ROOT / MANIFESTS["migration"]))
    cache = base["artifacts"]
    raw = read_artifact(RECOVERY_MANIFEST, cache)
    require(sha(raw) == MANIFEST_SHA256[RECOVERY_STAGE], "artifact-mismatch")
    manifest = exact(decode(raw), (
        "format stage extension_id failed_run_id failed_evidence_sha256 diagnosis_sha256 "
        "reconciliation_sha256 original_migration_sql_sha256 "
        "original_migration_manifest_sha256 corrected_migration_manifest_sha256 "
        "artifacts before_inventory after_inventory statements"), "artifact-mismatch")
    require(manifest["format"] == "i2-draft-demo-recovery-v1"
            and manifest["stage"] == RECOVERY_STAGE and manifest["extension_id"] == EXTENSION
            and manifest["failed_run_id"] == FAILED_RUN
            and manifest["original_migration_sql_sha256"] == OLD_SQL_HASH
            and manifest["original_migration_manifest_sha256"] == OLD_MANIFEST_HASH
            and manifest["corrected_migration_manifest_sha256"] ==
            sha(base["raw"]["migration"]), "artifact-mismatch")
    for key, (_, expected) in RETAINED.items():
        require(manifest[key] == expected, "artifact-mismatch")
    for item in manifest["artifacts"]:
        exact(item, "path raw_sha256", "artifact-mismatch")
        require(sha(read_artifact(item["path"], cache)) == item["raw_sha256"],
                "artifact-mismatch")
    require(sha(read_artifact(ORIGINAL_SQL, cache)) == OLD_SQL_HASH
            and sha(read_artifact(ORIGINAL_MANIFEST, cache)) == OLD_MANIFEST_HASH,
            "artifact-mismatch")
    full = base["manifests"]["migration"]
    partial = [t for t in full["after_inventory"]
               if t[0] in {v[0] for v in full["before_inventory"]} |
               {"ontology_i2.DemoExtension"}]
    require(manifest["before_inventory"] == partial
            and manifest["after_inventory"] == full["after_inventory"], "artifact-mismatch")
    old = decode(cache[ORIGINAL_MANIFEST])
    require(full["statements"][0] == old["statements"][0], "artifact-mismatch")
    expected = [{**item, "ordinal": i, "source_ordinal": item["ordinal"]}
                for i, item in enumerate(full["statements"][1:], 1)]
    require(canonical(manifest["statements"]) == canonical(expected), "artifact-mismatch")
    return {**base, "manifest": manifest,
            "raw": {**base["raw"], RECOVERY_STAGE: raw},
            "manifests": {**base["manifests"], RECOVERY_STAGE: manifest}}


def recovery_bundle(ledger):
    if ledger.bundle is None or RECOVERY_STAGE not in ledger.bundle["manifests"]:
        ledger.bundle = load_recovery_bundle(ledger.bundle)
    return ledger.bundle


def check_recovery_binding(permit, bundle):
    require(permit["failed_run_id"] == FAILED_RUN
            and permit["mode"] == "recover-migration" and permit["stage"] == RECOVERY_STAGE
            and permit["manifest_sha256"] == sha(bundle["raw"][RECOVERY_STAGE])
            and permit["migration_sha256"] == bundle["manifests"]["migration"]["sql_sha256"]
            and permit["expected_schema_sha256"] == digest(bundle["manifest"]["before_inventory"])
            and permit["import_id"] is None
            and permit["prior_verification_evidence_sha256"] is None, "approval-denied")
    for key, (_, value) in RETAINED.items():
        require(permit[key] == value == bundle["manifest"][key], "approval-denied")


def validate_history(ledger, runs):
    """Resolve the immutable failure through the same chain before credentials."""
    from demo_population_custody import EVIDENCE_LIMIT, read_private

    bundle = recovery_bundle(ledger)
    state = runs.get(FAILED_RUN)
    require(state is not None and not state["resolved"] and state["pending"] is None,
            "target-latched")
    permit, outcome = state["reservation"]["permit"], state["outcome"]
    require(permit["mode"] == "migrate" and permit["stage"] == "migration"
            and permit["manifest_sha256"] == OLD_MANIFEST_HASH
            and permit["migration_sha256"] == OLD_SQL_HASH
            and outcome is not None and outcome["outcome"] == "partial-applied"
            and outcome["code"] == "partial-ddl"
            and outcome["evidence_sha256"] == RETAINED["failed_evidence_sha256"][1],
            "custody-invalid")
    retained = {}
    for key, (path, expected) in RETAINED.items():
        raw = read_private(str(ROOT / path), EVIDENCE_LIMIT)
        require(sha(raw) == expected, "custody-invalid")
        retained[key] = decode(raw, EVIDENCE_LIMIT)
    raw_failed = read_private(outcome["evidence_path"], EVIDENCE_LIMIT)
    require(sha(raw_failed) == RETAINED["failed_evidence_sha256"][1], "custody-invalid")
    failed = retained["failed_evidence_sha256"]
    require(failed["permit"] == permit and failed["acknowledged_ddl"] == 1
            and failed["outcome"] == "partial-applied" and failed["code"] == "partial-ddl"
            and failed["manifests"]["migration"] ==
            bundle["artifacts"][ORIGINAL_MANIFEST].hex()
            and failed["config"]["profile"] == ledger.config["profile"]
            and failed["config"]["ledger_id"] == ledger.config["ledger_id"],
            "custody-invalid")
    operations = [(e["kind"], e["data"]["operation"]) for e in state["events"]]
    require(operations == [("intent", "ddl-1"), ("complete", "ddl-1"),
                           ("intent", "ddl-2"), ("complete", "ddl-2")],
            "custody-invalid")
    times = [utc(e["data"]["at_utc"]) for e in state["events"]]
    original_slice = decode(bundle["artifacts"][ORIGINAL_MANIFEST])["statements"][0]
    captures = [item for session in failed["sessions"] for item in session
                if item.get("kind") == "execute"
                and item["sql_sha256"] == original_slice["sha256"]]
    require(len(captures) == 1 and times == sorted(times)
            and utc(permit["not_before_utc"]) <= times[0]
            <= utc(captures[0]["started_at_utc"])
            <= utc(captures[0]["completed_at_utc"]) <= times[1]
            <= times[-1] <= utc(permit["expires_utc"]), "custody-invalid")
    original_window = failed["target"]["schema_change_window"]
    require(utc(original_window["not_before_utc"]) <= times[0]
            <= times[-1] <= utc(original_window["expires_utc"]), "custody-invalid")
    return state


def check_retained_objects(rows, retained):
    observed = {r["object_id"]: r for r in rows}
    require(len(observed) == len(rows)
            and all(observed.get(r["object_id"]) == r for r in retained), "schema-mismatch")


def composite_provenance(ledger, runs, recovery_state):
    failed = runs[FAILED_RUN]
    bundle = recovery_bundle(ledger)
    executed = []
    for source_ordinal in (2, 3, 4, 5):
        events = [e for e in recovery_state["events"]
                  if e["data"]["operation"] == "ddl-" + str(source_ordinal)]
        if len(events) == 2:
            executed.append({
                "source_ordinal": source_ordinal,
                "sha256": bundle["manifests"]["migration"]["statements"][source_ordinal - 1]["sha256"],
                "intent_at_utc": events[0]["data"]["at_utc"],
                "acknowledged_at_utc": events[1]["data"]["at_utc"],
            })
    return {
        "failed_run_id": FAILED_RUN,
        "failed_evidence_sha256": RETAINED["failed_evidence_sha256"][1],
        "retained_create": {
            "source_ordinal": 1,
            "sha256": bundle["manifests"]["migration"]["statements"][0]["sha256"],
            "original_sql_sha256": OLD_SQL_HASH,
            "original_manifest_sha256": OLD_MANIFEST_HASH,
            "intent_at_utc": failed["events"][0]["data"]["at_utc"],
            "acknowledged_at_utc": failed["events"][1]["data"]["at_utc"],
        },
        "recovery_run_id": recovery_state["reservation"]["permit"]["run_id"],
        "corrected_full_sql_sha256": bundle["manifests"]["migration"]["sql_sha256"],
        "corrected_full_manifest_sha256": sha(bundle["raw"]["migration"]),
        "executed_corrected_suffix": executed,
        "corrected_first_create_executed": False,
    }


def partial_inventory(bundle, completed):
    manifest = bundle["manifest"]
    names = {t[0] for t in manifest["before_inventory"]}
    names.update("ontology_i2." + s["table"] for s in manifest["statements"][:completed]
                 if s["operation"] == "create-table")
    return [t for t in manifest["after_inventory"] if t[0] in names]


def check_partial(observed, inventory):
    require(canonical(observed["schema"]) == canonical(inventory), "schema-mismatch")
    expected = {t[0].split(".")[1]: [] for t in inventory}
    require(observed["tables"] == expected, "existing-target")
    document = projection(inventory, expected)
    observed["projection_bytes"] = canonical(document).hex()
    observed["projection_sha256"] = digest(document)


def check_after(observed, bundle, permit, timestamp, bounds, events):
    from demo_population_operator import compare_rows

    require(canonical(observed["schema"]) == canonical(bundle["manifest"]["after_inventory"]),
            "schema-mismatch")
    expected = {t[0].split(".")[1]: [] for t in bundle["manifest"]["after_inventory"]}
    expected.update(expected_rows(bundle, permit, timestamp))
    compare_rows(observed["tables"], expected)
    uuid(permit["run_id"])
    insertion = [e for e in events if e["data"]["operation"] == "ddl-5"]
    require(len(insertion) == 2 and insertion[0]["kind"] == "intent"
            and insertion[1]["kind"] == "complete"
            and bounds[0] == events[0]["data"]["at_utc"]
            and utc(permit["not_before_utc"]) <= utc(bounds[0])
            <= utc(insertion[0]["data"]["at_utc"]) <= utc(timestamp)
            <= utc(insertion[1]["data"]["at_utc"]) <= utc(bounds[1])
            <= utc(permit["expires_utc"]), "readback-mismatch")
    document = projection(observed["schema"], observed["tables"])
    observed["projection_bytes"] = canonical(document).hex()
    observed["projection_sha256"] = digest(document)
    require(observed["projection_sha256"] == permit["expected_after_projection_sha256"],
            "readback-mismatch")


def recovery_write(ledger, runs, *, expected_run=None):
    states = [s for s in runs.values()
              if s["reservation"]["permit"]["mode"] == "recover-migration"
              and s["dispatched"]]
    require(len(states) == 1, "readback-mismatch")
    state = states[0]
    permit = state["reservation"]["permit"]
    require(expected_run is None or permit["run_id"] == expected_run, "readback-mismatch")
    check_recovery_binding(permit, recovery_bundle(ledger))
    require(state["pending"] is None and state["outcome"] is not None
            and state["outcome"]["outcome"] == "committed-unverified"
            and state["outcome"]["code"] is None
            and [(e["kind"], e["data"]["operation"]) for e in state["events"]] ==
            [(kind, "ddl-" + str(i)) for i in range(2, 6) for kind in ("intent", "complete")],
            "readback-mismatch")
    evidence = ledger.evidence(state, confirmed_write=True)
    require(evidence["acknowledged_ddl"] == 4 and evidence["cleanup_confirmed"] is True,
            "readback-mismatch")
    bundle = recovery_bundle(ledger)
    require(evidence["manifests"]["migration"] == bundle["raw"]["migration"].hex()
            and evidence["manifests"][RECOVERY_STAGE] == bundle["raw"][RECOVERY_STAGE].hex()
            and evidence["composite_provenance"] == composite_provenance(ledger, runs, state),
            "readback-mismatch")
    from demo_population_custody import EVIDENCE_LIMIT, read_private
    before_ref = exact(evidence["before_capture"], "path sha256", "custody-invalid")
    expected_path = state["reservation"]["evidence_path"][:-5] + ".before.json"
    require(before_ref["path"] == expected_path, "custody-invalid")
    before_raw = read_private(before_ref["path"], EVIDENCE_LIMIT)
    require(sha(before_raw) == before_ref["sha256"], "custody-invalid")
    before = decode(before_raw, EVIDENCE_LIMIT)
    require(before["permit"] == permit and before["config"] == evidence["config"],
            "custody-invalid")
    require(before["retained_objects"] == evidence["retained_objects"], "readback-mismatch")
    from adapters.operator_initialization_queries import QUERIES
    object_query_hash = sha(QUERIES["Q5"].sql.encode("utf-8"))
    captures = [item["rows"] for session in evidence["sessions"] for item in session
                if item.get("kind") == "query" and item["sql_sha256"] == object_query_hash]
    require(captures, "readback-mismatch")
    for rows in captures:
        check_retained_objects(rows, evidence["retained_objects"])
    check_partial(before["observation"], bundle["manifest"]["before_inventory"])
    require(before["observation"]["projection_sha256"] ==
            permit["expected_before_projection_sha256"], "readback-mismatch")
    check_after(evidence["observations"][-1], bundle, permit,
                evidence["write_timestamp_utc"], evidence["write_bounds"], state["events"])
    return state, evidence


def validate_completion(ledger, runs, data):
    exact(data, COMPLETION_FIELDS, "custody-invalid")
    require(data["failed_run_id"] == FAILED_RUN
            and data["failed_evidence_sha256"] == RETAINED["failed_evidence_sha256"][1],
            "custody-invalid")
    validate_history(ledger, runs)
    recovered, evidence = recovery_write(ledger, runs, expected_run=data["recovery_run_id"])
    require(not recovered["resolved"]
            and recovered["outcome"]["evidence_sha256"] == data["recovery_evidence_sha256"],
            "custody-invalid")
    verification = runs.get(data["verification_run_id"])
    require(verification is not None and not verification["composite_verification"],
            "custody-invalid")
    permit = verification["reservation"]["permit"]
    require(permit["mode"] == "verify" and permit["stage"] == RECOVERY_STAGE
            and permit["run_id"] not in (FAILED_RUN, data["recovery_run_id"])
            and permit["manifest_sha256"] == data["recovery_manifest_sha256"]
            == sha(recovery_bundle(ledger)["raw"][RECOVERY_STAGE])
            and verification["outcome"] is not None
            and verification["outcome"]["evidence_sha256"] == data["verification_evidence_sha256"],
            "custody-invalid")
    verified = ledger.evidence(verification)
    require(verified["cleanup_confirmed"] is True
            and verified["recovery_run_id"] == data["recovery_run_id"]
            and verified["recovery_evidence_sha256"] == data["recovery_evidence_sha256"]
            and verified["composite_provenance"] == evidence["composite_provenance"]
            and utc(verified["completed_at_utc"]) <= utc(data["at_utc"])
            <= utc(permit["expires_utc"]), "custody-invalid")
    check_after(verified["observations"][-1], recovery_bundle(ledger),
                recovered["reservation"]["permit"], evidence["write_timestamp_utc"],
                evidence["write_bounds"], recovered["events"])
    from adapters.operator_initialization_queries import QUERIES
    captured = [item["rows"] for session in verified["sessions"] for item in session
                if item.get("kind") == "query" and
                item["sql_sha256"] == sha(QUERIES["Q5"].sql.encode("utf-8"))]
    require(len(captured) == 1, "readback-mismatch")
    check_retained_objects(captured[0], evidence["retained_objects"])
    require(verified["observations"][-1]["projection_sha256"] ==
            permit["expected_observed_projection_sha256"], "readback-mismatch")
    runs[FAILED_RUN]["resolved"] = recovered["resolved"] = True
    verification["composite_verification"] = True


def run_recovery(*, mode, bundle, config_path, permit_path, custody_directory,
                 session_factory, connector=None, cli_runner=None, progress=None):
    from adapters.demo_population_odbc import COLUMNS, INSERTS, READS
    from adapters.operator_initialization import validate_token
    from adapters.operator_initialization_queries import QUERIES
    from adapters.operator_sql_preflight import OperatorConfig, _identity, run_azure_cli
    from demo_population_custody import Ledger, check_window, load_inputs
    from demo_population_operator import normalize, result

    deadline = time.monotonic() + 175
    ledger = session = permit = token = None
    path = evidence_hash = None
    outcome, code, acknowledged, committed = "not-applied", None, 0, False
    dispatched = False
    retained_objects = None
    cleanup_ok = True
    evidence = {"format": "i2-draft-demo-recovery-evidence-v1",
                "started_at_utc": now(), "observations": [], "sessions": [],
                "manifests": {s: bundle["raw"][s].hex() for s in ("migration", RECOVERY_STAGE)}}

    def close():
        nonlocal session, cleanup_ok
        if session is not None:
            old, session = session, None
            try:
                old.close()
            except BaseException:
                cleanup_ok = False
                raise
            finally:
                evidence["sessions"].append(old.trace)

    def observe():
        nonlocal retained_objects
        check_window(permit, target)
        require(time.monotonic() < deadline, "timeout")
        value = normalize(session.observe(config, target, migration=mode == "recover-migration"),
                          bundle, target)
        objects = value["metadata"]["Q5"]
        if retained_objects is None:
            retained_objects = objects
            evidence["retained_objects"] = objects
        else:
            check_retained_objects(objects, retained_objects)
        # Full raw rows/IDs remain once in session query captures, not duplicated
        # for every intermediate inventory in the bounded final evidence.
        evidence["observations"].append({k: v for k, v in value.items() if k != "metadata"})
        return evidence["observations"][-1]

    def open_session():
        nonlocal session
        require(session is None, "cleanup-failed")
        check_window(permit, target)
        try:
            validate_token(token, operator, {"expected_user_oid": config["expected_operator_oid"]},
                           utc(now()), max(15, deadline - time.monotonic()))
        except Exception:
            raise DemoError("identity-denied") from None
        session = session_factory(profile, token, autocommit=True, deadline=deadline,
                                  connector=connector)

    def event(kind, operation):
        timestamp = now()
        ledger.append(kind, {"run_id": permit["run_id"], "operation": operation,
                             "at_utc": timestamp})
        return timestamp

    try:
        try:
            config, permit, target, profile = load_inputs(config_path, permit_path, mode, bundle)
        except DemoError:
            raise
        except Exception:
            raise DemoError("config-invalid") from None
        ledger = Ledger(config, custody_directory, bundle=bundle).__enter__()
        runs, _ = ledger._states()
        try:
            validate_history(ledger, runs)
        except OSError:
            raise DemoError("custody-invalid") from None
        path = ledger.reserve(permit)
        if progress:
            progress({"run_id": permit["run_id"]})
        evidence.update(config=config, permit=permit, target=target)
        expected_schema = digest(bundle["manifest"][
            "after_inventory" if mode == "verify" else "before_inventory"])
        require(permit["expected_schema_sha256"] == expected_schema, "approval-denied")
        if mode == "recover-migration":
            # Runtime run ID/time are excluded from this deterministic payload.
            # Reject a bad binding before credentials, intents or corrective SQL;
            # the actual insertion timestamp is still generated at slice 5.
            preflight_singleton = expected_rows(bundle, permit, now())["DemoExtension"][0]
            require(digest({k: v for k, v in preflight_singleton.items()
                            if k not in ("run_id", "installed_at_utc")}) ==
                    permit["payload_sha256"], "approval-denied")
        old_recovery = old_evidence = None
        if mode == "verify":
            old_recovery, old_evidence = recovery_write(ledger, ledger._states()[0])
            evidence.update(
                recovery_run_id=old_recovery["reservation"]["permit"]["run_id"],
                recovery_evidence_sha256=old_recovery["outcome"]["evidence_sha256"],
                composite_provenance=old_evidence["composite_provenance"])
            retained_objects = old_evidence["retained_objects"]
            evidence["retained_objects"] = retained_objects
        operator = OperatorConfig(profile, frozenset({(profile.host, profile.database)}),
                                  config["expected_tenant_id"], config["expected_subscription_id"])
        try:
            token = _identity(operator, cli_runner or run_azure_cli)
        except Exception:
            raise DemoError("identity-denied") from None
        open_session()
        before = observe()
        if mode == "verify":
            check_after(before, bundle, old_recovery["reservation"]["permit"],
                        old_evidence["write_timestamp_utc"], old_evidence["write_bounds"],
                        old_recovery["events"])
            require(before["projection_sha256"] == permit["expected_observed_projection_sha256"],
                    "readback-mismatch")
            close()
            outcome = "verified"
        else:
            check_partial(before, bundle["manifest"]["before_inventory"])
            expected_before = permit["expected_before_projection_sha256"] if (
                mode == "recover-migration") else permit["expected_observed_projection_sha256"]
            require(before["projection_sha256"] == expected_before, "readback-mismatch")
            if mode == "inspect":
                close()
                outcome = "inspected"
            else:
                syntax = [bundle["artifacts"][SQL][
                    s["byte_offset"]:s["byte_offset"] + s["byte_length"]].decode("utf-8")
                    for s in bundle["manifest"]["statements"]]
                syntax += [INSERTS["DemoImportReceipt"], READS["DemoImportReceipt"],
                           "SELECT [checkpoint] FROM ontology_i2.DemoImportReceipt WITH (UPDLOCK,HOLDLOCK)"]
                evidence["native_parse_coverage"] = {
                    "status": "unsupported",
                    "reason": "parseonly-driver-nonexecution-not-qualified",
                    "statement_sha256": [sha(sql.encode("utf-8")) for sql in syntax],
                    "execution_fallback": False,
                }
                evidence["before_capture"] = ledger.checkpoint(permit, {
                    "config": config, "permit": permit, "target": target,
                    "observation": before, "session_trace": session.trace,
                    "retained_objects": retained_objects,
                    "native_parse_coverage": evidence["native_parse_coverage"],
                })
                for item in bundle["manifest"]["statements"]:
                    current = observe()
                    check_partial(current, partial_inventory(bundle, acknowledged))
                    check_window(permit, target)
                    settings = session.query(QUERIES["Q14"].sql, (), 1)[0]
                    require([settings[k] for k, _ in QUERIES["Q14"].columns] ==
                            [0, 0, 15000, 0, 1, 1, 1, 1, 1, 1, 0],
                            "transaction-unsupported")
                    operation = "ddl-" + str(item["source_ordinal"])
                    start = event("intent", operation)
                    dispatched = True
                    if acknowledged == 0:
                        evidence["write_bounds"] = [start, None]
                    params = ()
                    if item["source_ordinal"] == 5:
                        timestamp = now()
                        rows = expected_rows(bundle, permit, timestamp)
                        singleton = rows["DemoExtension"][0]
                        evidence.update(written_rows=rows, write_timestamp_utc=timestamp)
                        params = tuple(singleton[c] for c in COLUMNS["DemoExtension"])
                    raw = bundle["artifacts"][SQL][
                        item["byte_offset"]:item["byte_offset"] + item["byte_length"]]
                    try:
                        session.execute(raw.decode("utf-8"), params)
                    except Exception:
                        if getattr(session, "acknowledged_failure", False):
                            event("complete", operation)
                        raise
                    end = event("complete", operation)
                    acknowledged += 1
                    evidence["write_bounds"][1] = end
                committed = True
                close()
                open_session()
                after = observe()
                state = ledger._states()[0][permit["run_id"]]
                check_after(after, bundle, permit, timestamp, evidence["write_bounds"],
                            state["events"])
                evidence["composite_provenance"] = composite_provenance(
                    ledger, ledger._states()[0], state)
                close()
                outcome = "committed-unverified"
    except BaseException as exc:
        code = exc.code if isinstance(exc, DemoError) else (
            "cancelled" if isinstance(exc, (KeyboardInterrupt, CancelledError)) else
            "timeout" if isinstance(exc, TimeoutError) else "sql-failed")
        if committed:
            outcome = "committed-unverified"
        elif dispatched:
            pending = ledger._states()[0][permit["run_id"]]["pending"]
            outcome = "unknown" if pending else "partial-applied"
            if not pending:
                code = "partial-ddl"
    finally:
        try:
            close()
            require(cleanup_ok and code != "cleanup-failed", "cleanup-failed")
            evidence["cleanup_confirmed"] = True
        except BaseException:
            evidence["cleanup_confirmed"] = False
            code = "cleanup-failed"
            outcome = "committed-unverified" if committed else (
                "unknown" if dispatched else "not-applied")
        token = None
        if ledger is not None:
            try:
                if path is not None:
                    evidence.update(completed_at_utc=now(), outcome=outcome, code=code,
                                    acknowledged_ddl=acknowledged)
                    evidence_hash = ledger.capture(path, evidence)
                    ledger.append("outcome", {
                        "run_id": permit["run_id"], "code": code, "outcome": outcome,
                        "evidence_path": path, "evidence_sha256": evidence_hash})
                    if mode == "verify" and code is None and outcome == "verified":
                        check_window(permit, target)
                        completion = {
                            "failed_run_id": FAILED_RUN,
                            "failed_evidence_sha256": RETAINED["failed_evidence_sha256"][1],
                            "recovery_run_id": evidence["recovery_run_id"],
                            "recovery_evidence_sha256": evidence["recovery_evidence_sha256"],
                            "verification_run_id": permit["run_id"],
                            "verification_evidence_sha256": evidence_hash,
                            "recovery_manifest_sha256": sha(bundle["raw"][RECOVERY_STAGE]),
                            "at_utc": now(),
                        }
                        validate_completion(ledger, ledger._states()[0], completion)
                        ledger.append("recovery-completion", completion)
            except BaseException:
                code = "evidence-failed"
                outcome = "committed-unverified" if committed else (
                    "unknown" if dispatched else "not-applied")
            finally:
                try:
                    ledger.close()
                except BaseException:
                    code = "cleanup-failed"
    counts = ({name: len(rows) for name, rows in evidence["observations"][-1]["tables"].items()}
              if evidence["observations"] else {})
    return result(mode, run_id=permit["run_id"] if permit else None, code=code, outcome=outcome,
                  manifest_sha256=sha(bundle["raw"][RECOVERY_STAGE]),
                  evidence_sha256=evidence_hash, counts=counts)
