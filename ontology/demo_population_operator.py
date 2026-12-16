"""Default-off, finite operator orchestration with explicit collaborator injection."""

from asyncio import CancelledError
import time

from adapters.demo_population_dml_odbc import Odbc
from adapters.demo_population_odbc import COLUMNS
from adapters.operator_initialization import validate_token
from adapters.operator_sql_preflight import OperatorConfig, _identity, run_azure_cli
from demo_population import (
    DemoError, SQL, STAGES, TABLES, canonical, decode, digest, expected_rows,
    load_bundle, now, projection, require, sha, utc, uuid,
)
from demo_population_custody import Ledger, check_window, load_inputs


def result(mode, *, run_id=None, code=None, outcome="not-applied",
           manifest_sha256=None, evidence_sha256=None, counts=None):
    return {"mode": mode, "run_id": run_id, "code": code, "outcome": outcome,
            "counts": counts or {}, "manifest_sha256": manifest_sha256,
            "evidence_sha256": evidence_sha256}


def normalize(observed, bundle, target):
    """Canonical source identities; raw names, flags and IDs remain in evidence."""
    inventory = bundle["manifests"]["migration"]["after_inventory"]
    expected = {table[0]: table for table in inventory}
    for table in observed["schema"]:
        require(table[0] in expected, "schema-mismatch")
        for column in table[1]:
            declared = next((c for c in expected[table[0]][1] if c[0] == column[0]), None)
            require(declared is not None, "schema-mismatch")
            if declared[2] == "$database":
                require(column[2] == target["database_collation"], "schema-mismatch")
                column[2] = "$database"
    return observed


def check_schema(observed, bundle, *, before_migration=False):
    manifest = bundle["manifests"]["migration"]
    inventory = manifest["before_inventory" if before_migration else "after_inventory"]
    require(canonical(observed["schema"]) == canonical(inventory), "schema-mismatch")


def compare_rows(actual, expected):
    require(set(actual) == set(expected), "readback-mismatch")
    for table, rows in expected.items():
        require(sorted((canonical(r) for r in actual[table])) ==
                sorted((canonical(r) for r in rows)), "readback-mismatch")


def validate_dynamic(observed, bundle, ledger, stages, current=None, interval=None):
    """Compare every persisted byte to retained stage evidence or the current write."""
    expected = {name: [] for name in observed["tables"]}
    times, runs, imports = [], set(), set()
    for stage in stages:
        if current is not None and current["stage"] == stage:
            permit = current
            timestamp = current["_timestamp"]
            bounds = interval
            source_bundle = {**bundle, "manifest": bundle["manifests"][stage]}
            # Private implementation-only timestamp is not part of the permit.
            rows = expected_rows(source_bundle, permit, timestamp)
        else:
            state, evidence = ledger.completed_write(stage)
            permit = state["reservation"]["permit"]
            if permit["mode"] == "recover-migration":
                require(stage == "migration"
                        and evidence["manifests"]["migration"] ==
                        bundle["raw"]["migration"].hex(), "readback-mismatch")
            else:
                require(permit["manifest_sha256"] == sha(bundle["raw"][stage]),
                        "readback-mismatch")
            rows = evidence["written_rows"]
            timestamp = evidence["write_timestamp_utc"]
            bounds = evidence["write_bounds"]
            source_bundle = {**bundle, "manifest": bundle["manifests"][stage]}
            compare_rows(rows, expected_rows(source_bundle, permit, timestamp))
            require(evidence["permit"] == permit, "readback-mismatch")
        # Timestamp omissions from the state hash are not omissions from
        # validation: bind them to the durable dispatch/acknowledgement records.
        state = ledger._states()[0].get(permit["run_id"])
        require(state is not None, "readback-mismatch")
        events = state["events"]
        require(events and events[0]["kind"] == "intent", "readback-mismatch")
        recovery = permit["mode"] == "recover-migration"
        insertion = [e for e in events if not recovery or e["data"]["operation"] == "ddl-5"]
        first_ack = next((e["data"]["at_utc"] for e in insertion
                          if e["kind"] == "complete"), None)
        insertion_start = insertion[0]["data"]["at_utc"] if insertion else None
        require(first_ack is not None
                and bounds[0] == events[0]["data"]["at_utc"]
                and utc(bounds[0]) <= utc(timestamp) <= utc(first_ack),
                "readback-mismatch")
        require(insertion_start is not None and utc(insertion_start) <= utc(timestamp),
                "readback-mismatch")
        uuid(permit["run_id"])
        require(permit["run_id"] not in runs, "readback-mismatch")
        runs.add(permit["run_id"])
        if stage != "migration":
            uuid(permit["import_id"])
            require(permit["import_id"] not in imports, "readback-mismatch")
            imports.add(permit["import_id"])
        require(bounds is not None and len(bounds) == 2
                and utc(permit["not_before_utc"]) <= utc(bounds[0]) <= utc(timestamp)
                <= utc(bounds[1]) <= utc(permit["expires_utc"]), "readback-mismatch")
        times.append(utc(timestamp))
        for name, additions in rows.items():
            require(name in expected, "readback-mismatch")
            expected[name].extend(additions)
    require(times == sorted(times), "readback-mismatch")
    compare_rows(observed["tables"], expected)


def stage_expectation(mode, stage):
    count = STAGES.index(stage)
    if mode == "verify":
        count += 1
    return STAGES[:count]


def validate_state(observed, bundle, ledger, permit, *, after=False,
                   current=None, interval=None):
    stage, mode = permit["stage"], permit["mode"]
    active = (STAGES[:STAGES.index(stage) + 1] if after else
              stage_expectation("verify" if mode == "verify" else "inspect", stage))
    check_schema(observed, bundle, before_migration=not active)
    validate_dynamic(observed, bundle, ledger, active, current, interval)
    projected = projection(observed["schema"], observed["tables"])
    projected_hash = digest(projected)
    if mode in ("inspect", "verify"):
        expected = permit["expected_observed_projection_sha256"]
    else:
        expected = permit["expected_after_projection_sha256" if after
                          else "expected_before_projection_sha256"]
    require(projected_hash == expected, "readback-mismatch")
    observed["projection_bytes"] = canonical(projected).hex()
    observed["projection_sha256"] = projected_hash
    return observed


def run(*, enabled=False, mode=None, manifest_path=None, config_path=None,
        permit_path=None, custody_directory=None, connector=None, cli_runner=None,
        session_factory=Odbc, progress=None):
    """Library entry. Tests inject low-level sessions/CLI; production has no fallback."""
    if enabled is not True:
        return result(mode, code="disabled", outcome="disabled")
    outcome, code, invocation_hash, evidence_hash = "not-applied", None, None, None
    connection = ledger = None
    evidence_path = None
    permit = None
    evidence = {"format": "i2-draft-demo-evidence-v1", "started_at_utc": now(),
                "observations": [], "sessions": []}
    writing = mode in ("migrate", "definitions", "instances")
    committed = dispatched = commit_sent = transaction = False
    acknowledged_ddl = 0
    deadline = time.monotonic() + 175

    def open_session(autocommit):
        nonlocal connection
        require(connection is None, "cleanup-failed")
        check_window(permit, target)
        validate_token(token, operator_config,
                       {"expected_user_oid": config["expected_operator_oid"]},
                       utc(now()), max(15, deadline - time.monotonic()))
        connection = session_factory(profile, token, autocommit=autocommit,
                                     deadline=deadline, connector=connector)

    def close_session():
        nonlocal connection
        if connection is not None:
            old, connection = connection, None
            try:
                old.close()
            finally:
                evidence["sessions"].append(old.trace)

    def observe():
        check_window(permit, target)
        observed = normalize(connection.observe(
            config, target, migration=mode == "migrate",
            write_stage=permit["stage"] if writing and mode != "migrate" else None),
                             bundle, target)
        evidence["observations"].append(observed)
        return observed

    def event(kind, operation):
        timestamp = now()
        ledger.append(kind, {"run_id": permit["run_id"], "operation": operation,
                             "at_utc": timestamp})
        return timestamp

    def dispatch(operation, call):
        nonlocal dispatched
        check_window(permit, target)
        require(time.monotonic() < deadline, "timeout")
        if transaction:
            require(time.monotonic() < transaction_end, "timeout")
        pending = ledger._states()[0][permit["run_id"]]["pending"]
        if pending is None:
            event("intent", operation)
        else:
            require(pending == operation, "custody-invalid")
        dispatched = True
        try:
            call()
        except Exception:
            if mode == "migrate" and getattr(connection, "acknowledged_failure", False):
                event("complete", operation)
            raise
        event("complete", operation)

    try:
        require(mode in ("validate", "inspect", "migrate", "definitions", "instances", "verify",
                         "recover-migration"),
                "request-invalid")
        private = (config_path, permit_path, custody_directory)
        require(all(p is None for p in private) if mode == "validate" else
                all(type(p) is str for p in private), "request-invalid")
        try:
            bundle = load_bundle(manifest_path)
        except DemoError:
            raise
        except Exception:
            raise DemoError("artifact-mismatch") from None
        stage = bundle["manifest"]["stage"]
        if stage == "migration-recovery":
            require(mode in ("validate", "inspect", "recover-migration", "verify"),
                    "request-invalid")
            if mode != "validate":
                from demo_population_recovery import run_recovery
                return run_recovery(
                    mode=mode, bundle=bundle, config_path=config_path,
                    permit_path=permit_path, custody_directory=custody_directory,
                    connector=connector, cli_runner=cli_runner,
                    session_factory=session_factory, progress=progress)
        require(mode in ("validate", "inspect", "verify") or
                mode == ("migrate" if stage == "migration" else stage), "request-invalid")
        invocation_hash = sha(bundle["raw"][stage])
        if mode == "validate":
            return result(mode, outcome="validated", manifest_sha256=invocation_hash)
        try:
            config, permit, target, profile = load_inputs(config_path, permit_path, mode, bundle)
        except DemoError:
            raise
        except Exception:
            raise DemoError("config-invalid") from None
        ledger = Ledger(config, custody_directory, bundle=bundle).__enter__()
        evidence_path = ledger.reserve(permit)
        if progress is not None:
            progress({"run_id": permit["run_id"]})
        evidence.update({"config": config, "permit": permit, "target": target,
                         "manifests": {s: raw.hex() for s, raw in bundle["raw"].items()}})
        expected_schema_hash = bundle["manifests"]["migration"][
            "base_schema_sha256" if stage == "migration" and mode != "verify"
            else "after_schema_sha256"]
        require(permit["expected_schema_sha256"] == expected_schema_hash, "approval-denied")
        if writing and stage != "migration":
            prior_evidence = ledger.predecessor(permit)
            evidence["prior_verification"] = {
                "evidence_sha256": permit["prior_verification_evidence_sha256"],
                "run_id": prior_evidence["permit"]["run_id"],
                "stage": prior_evidence["permit"]["stage"],
            }
        operator_config = OperatorConfig(
            profile, frozenset({(profile.host, profile.database)}),
            config["expected_tenant_id"], config["expected_subscription_id"])
        try:
            token = _identity(operator_config, cli_runner or run_azure_cli)
            validate_token(token, operator_config,
                           {"expected_user_oid": config["expected_operator_oid"]},
                           utc(now()), 180)
        except Exception:
            raise DemoError("identity-denied") from None
        evidence["identity_checked_at_utc"] = now()
        # Migration and read modes are autocommit. Imports explicitly are not.
        open_session(not writing or mode == "migrate")
        if writing and mode != "migrate":
            transaction = True
            transaction_end = min(deadline, time.monotonic() + 60)
            connection.begin()
        before = observe()
        if writing and stage == "migration" and any(
                name in before["tables"] for name in TABLES):
            raise DemoError("existing-target")
        validate_state(before, bundle, ledger, permit)
        if not writing:
            close_session()
            outcome = "inspected" if mode == "inspect" else "verified"
        else:
            written = None
            check_window(permit, target)
            first_operation = "ddl-1" if mode == "migrate" else "DemoImportReceipt-0"
            evidence["write_bounds"] = [event("intent", first_operation), None]
            dispatched = True
            timestamp = now()
            working_permit = {**permit, "_timestamp": timestamp}
            written = expected_rows(bundle, permit, timestamp)
            evidence["written_rows"] = written
            evidence["write_timestamp_utc"] = timestamp
            if mode == "migrate":
                singleton = next(iter(written.values()))[0]
                projected_singleton = {k: v for k, v in singleton.items()
                                       if k not in ("run_id", "installed_at_utc")}
                require(digest(projected_singleton) == permit["payload_sha256"],
                        "approval-denied")
                raw_sql = bundle["artifacts"][SQL]
                for item in bundle["manifest"]["statements"]:
                    start, length = item["byte_offset"], item["byte_length"]
                    sql = raw_sql[start:start + length].decode("utf-8")
                    params = (tuple(singleton[c] for c in COLUMNS["DemoExtension"])
                              if item["ordinal"] == 5 else ())
                    dispatch("ddl-" + str(item["ordinal"]),
                             lambda sql=sql, params=params: connection.execute(sql, params))
                    acknowledged_ddl += 1
                committed = True
            else:
                # All rows are finite and inserted once; never executemany retries.
                for table, rows in written.items():
                    for index, row in enumerate(rows):
                        dispatch(table + "-" + str(index),
                                 lambda table=table, row=row: connection.insert(table, row))
                evidence["write_bounds"][1] = now()
                inside = observe()
                validate_state(inside, bundle, ledger, permit, after=True,
                               current=working_permit, interval=evidence["write_bounds"])
                check_window(permit, target)
                require(time.monotonic() < transaction_end, "timeout")
                event("intent", "commit")
                commit_sent = True
                connection.commit()
                committed = True
                transaction = False
                event("complete", "commit")
            evidence["write_bounds"][1] = now()
            close_session()
            # The prior connection is closed before any new connection is made.
            open_session(True)
            after = observe()
            validate_state(after, bundle, ledger, permit, after=True,
                           current=working_permit, interval=evidence["write_bounds"])
            close_session()
            outcome = "verified"
            evidence["independent_process_verification_required"] = True
    except BaseException as exc:
        code = exc.code if isinstance(exc, DemoError) else (
            "cancelled" if isinstance(exc, (KeyboardInterrupt, CancelledError)) else
            "timeout" if isinstance(exc, TimeoutError) else "sql-failed")
        if committed:
            outcome = "committed-unverified"
        elif commit_sent:
            outcome, code = "unknown", "commit-unknown"
        elif mode == "migrate" and dispatched:
            # Any missing completion is unknown even if prior slices were confirmed.
            pending = ledger._states()[0][permit["run_id"]]["pending"] if ledger else True
            if pending:
                outcome = "unknown"
            elif acknowledged_ddl:
                outcome, code = "partial-applied", "partial-ddl"
        elif transaction and connection is not None:
            try:
                connection.rollback()
                transaction = False
                pending = ledger._states()[0][permit["run_id"]]["pending"]
                if pending:
                    event("complete", pending)
                close_session()
                open_session(True)
                rolled_back = observe()
                validate_state(rolled_back, bundle, ledger, permit)
                close_session()
                outcome = "rolled-back"
            except BaseException:
                outcome, code = "unknown", "rollback-unconfirmed"
        elif dispatched:
            outcome = "unknown"
    finally:
        try:
            close_session()
        except BaseException:
            code = "cleanup-failed"
            outcome = "committed-unverified" if committed else (
                "unknown" if dispatched else "not-applied")
        # Never retain the token, even in private evidence.
        token = None
        if ledger is not None:
            try:
                if evidence_path is not None:
                    evidence.update({"completed_at_utc": now(), "outcome": outcome,
                                     "code": code, "acknowledged_ddl": acknowledged_ddl})
                    evidence_hash = ledger.capture(evidence_path, evidence)
                    ledger.append("outcome", {
                        "run_id": permit["run_id"], "code": code, "outcome": outcome,
                        "evidence_path": evidence_path, "evidence_sha256": evidence_hash})
            except BaseException:
                code = "evidence-failed"
                outcome = "committed-unverified" if committed else (
                    "unknown" if dispatched else "not-applied")
            finally:
                try:
                    ledger.close()
                except BaseException:
                    code = "cleanup-failed"
        # No return from finally: offline validate preserves its safe return.
    counts = {}
    if evidence["observations"]:
        counts = {name: len(rows) for name, rows in evidence["observations"][-1]["tables"].items()}
    return result(mode, run_id=permit["run_id"] if permit else None, code=code,
                  outcome=outcome, manifest_sha256=invocation_hash,
                  evidence_sha256=evidence_hash, counts=counts)
