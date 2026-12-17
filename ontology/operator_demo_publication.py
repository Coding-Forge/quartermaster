"""Closed operator CLI, parent-owned admission and supervised publication worker."""

import json
import os
import select
import signal
import struct
import sys
import time

from demo_publication import (
    MODES,
    PublicationError,
    PublicationOutcome,
    candidate_from_capture,
    canonical,
    check,
    check_window,
    construct_release,
    decode,
    exact,
    failure_code,
    now,
    run,
    sha,
    utc,
    validate_new_rows,
    validation_row,
)


def _identity(inputs, runner, deadline):
    """Existing bounded Government human CLI and unsigned claim consistency checks."""
    from adapters.operator_initialization import validate_token
    from adapters.operator_sql_preflight import OperatorConfig, _identity, run_azure_cli

    population = inputs["population"]
    config = OperatorConfig(
        inputs["profile"],
        frozenset({(inputs["profile"].host, inputs["profile"].database)}),
        population["expected_tenant_id"], population["expected_subscription_id"])
    token = _identity(config, runner or run_azure_cli)
    validate_token(token, config, {
        "expected_user_oid": population["expected_operator_oid"],
    }, utc(now()), max(180, deadline - time.monotonic()))
    import base64

    encoded = token.split(".")[1]
    claims = decode(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)), 32768)
    comparisons = {
        "cloud": "AzureUSGovernment", "human_account": True, "matched": True,
        "tenant_id": population["expected_tenant_id"],
        "subscription_id": population["expected_subscription_id"],
        "operator_oid": claims["oid"], "issuer": claims["iss"], "audience": claims["aud"],
        "expires_epoch": claims["exp"], "not_before_epoch": claims["nbf"],
        "claim_inspection_not_signature_verification": True,
    }
    return token, comparisons


def _statement(inputs, operation):
    from adapters.demo_publication_odbc import CONTROLS, INSERTS, QUERIES

    if operation in ("identity-cli", "connect", "close"):
        return None
    if operation in QUERIES:
        return QUERIES[operation].sql
    if operation in CONTROLS:
        return CONTROLS[operation]
    if operation.startswith("insert:"):
        table = operation.split(":", 1)[1]
        check(table in INSERTS, "request-invalid")
        return inputs["slices"][6] if table == "DemoPublicationExtension" else INSERTS[table]
    if operation in tuple(f"ddl:{i}" for i in range(1, 7)):
        return inputs["slices"][int(operation.split(":")[1]) - 1]
    raise PublicationError("request-invalid")


def worker(channel, inputs, deadline, cli_runner=None, session_factory=None, inherited_fds=()):
    """No caller can select an unsupervised production transport."""
    os.setsid()
    for fd in inherited_fds:
        os.close(fd)  # Original lock/custody belongs to the parent, not the worker.
    from adapters.demo_publication_odbc import (
        CONTROLS,
        PASS,
        PRE_PASS,
        PublicationSession,
    )

    session = None
    active = commit_attempted = commit_acknowledged = False
    rollback_confirmed = idle_confirmed = closed = False
    cleanup_code = code = candidate = identity_comparisons = None
    passes, prepasses = [], []
    new_rows = {"events": [], "release": None}
    if inputs["mode"] == "install":
        new_rows = {"acknowledged_ddl": 0, "pre_install_passes": [], "installed_capture": None}
    context = None
    cleanup = False
    transaction_deadline = None

    def send(value):
        raw = canonical(value)
        check(len(raw) <= 2 * 1024 * 1024, "bounds-exceeded")
        channel.send_bytes(raw)

    def request(operation):
        if not cleanup:
            check_window(inputs["permit"], inputs["owner"])
            check(time.monotonic() < deadline, "timeout")
            if transaction_deadline is not None:
                check(time.monotonic() < transaction_deadline, "timeout")
        statement = _statement(inputs, operation)
        send({"type": "dispatch", "operation": operation,
              "sql_sha256": sha(statement.encode("ascii")) if statement else None,
              "started_at_utc": now(), "cleanup": cleanup, "context": context})
        ack = decode(channel.recv_bytes(4096), 4096)
        exact(ack, "allow code")
        check(ack["allow"] is True, ack["code"] or "approval-denied")

    def perform(operation, row=None):
        nonlocal commit_attempted, commit_acknowledged, active
        if operation == "begin":
            active = True  # Possible dispatch, not acknowledgement.
        if operation == "commit":
            commit_attempted = True
        request(operation)
        try:
            rows = session.dispatch(operation, row=row, cleanup=cleanup)
            send({"type": "returned", "operation": operation, "rows": rows,
                  "completed_at_utc": now(), "code": None})
            if operation == "commit":
                commit_acknowledged = True
                active = False
            if operation == "rollback":
                active = False
            return rows
        except BaseException as exc:
            send({"type": "returned", "operation": operation, "rows": None,
                  "completed_at_utc": now(), "code": failure_code(exc)})
            raise

    def state(expected, *, rollback=False):
        nonlocal idle_confirmed
        rows = perform("state")
        check(rows == [{
            "transaction_count": expected, "transaction_state": expected,
            "lock_timeout_ms": 15000, "implicit_transactions": 0, "isolation_level": 4,
            "xact_abort": 1,
        }], "rollback-unconfirmed" if rollback else "transaction-unsupported")
        idle_confirmed = expected == 0

    def begin():
        nonlocal transaction_deadline, idle_confirmed
        state(0)
        transaction_deadline = min(deadline, time.monotonic() + 60)
        idle_confirmed = False
        perform("begin")
        state(1)

    def rollback():
        nonlocal rollback_confirmed, transaction_deadline
        perform("rollback")
        transaction_deadline = None
        state(0, rollback=True)
        rollback_confirmed = True

    def acquire(group, index, installed=True):
        nonlocal context
        context = [group, index]
        observed = {}
        for operation in PASS if installed else PRE_PASS:
            observed[operation] = perform(operation)
        context = None
        return observed

    def two_pass(group, installed=True):
        observations = [acquire(group, i, installed) for i in range(2)]
        check(observations[0] == observations[1], "drift-detected")
        return observations

    def locks():
        check(perform("lock:extension") == [{"singleton": 1}], "schema-mismatch")
        events = perform("lock:events")
        check(perform("lock:release") == [], "release-conflict")
        if inputs["mode"] == "validate-current":
            check(events == [], "event-conflict")
        else:
            check(events == [{"event_sequence": 1}], "event-conflict")

    def gate():
        send({"type": "gate", "candidate": candidate, "new_rows": new_rows})
        ack = decode(channel.recv_bytes(4096), 4096)
        exact(ack, "allow code")
        check(ack["allow"] is True, ack["code"] or "approval-denied")

    try:
        request("identity-cli")
        token, identity_comparisons = _identity(inputs, cli_runner, deadline)
        send({"type": "returned", "operation": "identity-cli", "rows": [],
              "completed_at_utc": now(), "code": None})
        send({"type": "identity", "comparisons": identity_comparisons})
        request("connect")
        session = (session_factory or PublicationSession)(
            inputs["profile"], token, deadline=deadline, permit=inputs["permit"],
            owner=inputs["owner"], slices=inputs["slices"])
        token = None
        send({"type": "returned", "operation": "connect", "rows": [],
              "completed_at_utc": now(), "code": None})
        for operation in CONTROLS:
            if operation.startswith("setup:"):
                perform(operation)
        if inputs["mode"] == "install":
            begin()
            prepasses = two_pass("pre", installed=False)
            for observation in prepasses:
                candidate_from_capture(observation, inputs, installed=False)
            rollback()
            new_rows["pre_install_passes"] = prepasses
            for index in range(1, 7):
                perform(f"ddl:{index}")
                new_rows["acknowledged_ddl"] = index
            extension = {
                "singleton": 1, "extension_id": "i2-demo-publication-1",
                "workflow_id": inputs["policy"]["workflow_id"],
                "install_run_id": inputs["permit"]["run_id"], "installed_at_utc": now(),
                "migration_sha256": inputs["manifest"]["sql_sha256"],
                "manifest_sha256": inputs["permit"]["manifest_sha256"],
                "policy_sha256": inputs["permit"]["policy_sha256"],
                **{k: inputs["policy"][k] for k in (
                    "target_evidence_sha256", "historical_ledger_sha256", "baseline_sha256")},
            }
            perform("insert:DemoPublicationExtension", extension)
            new_rows["acknowledged_ddl"] = 7
            begin()
            passes = two_pass("main")
            candidate, original = candidate_from_capture(passes[0], inputs)
            validate_new_rows(passes[0], inputs, candidate, original)
            check(passes[0]["rows:DemoPublicationExtension"] == [extension], "payload-invalid")
            new_rows["installed_capture"] = passes[0]
            rollback()
        else:
            begin()
            if inputs["mode"] in ("validate-current", "publish"):
                locks()
            passes = two_pass("main")
            candidate, original = candidate_from_capture(passes[0], inputs)
            new_rows = {"events": passes[0]["rows:DemoPublicationEvent"],
                        "release": passes[0]["rows:DemoPublishedCatalog"][0]
                        if passes[0]["rows:DemoPublishedCatalog"] else None}
            if inputs["mode"] == "inspect-install" and inputs.get("recovery"):
                second_candidate, second_original = candidate_from_capture(passes[1], inputs)
                validate_new_rows(passes[1], inputs, second_candidate, second_original)
            if inputs["mode"] == "validate-current":
                validate_new_rows(passes[0], inputs, candidate, original, stage="inspect-install")
                row = validation_row(inputs, candidate, passes, now())
                perform("insert:DemoPublicationEvent", row)
                post = acquire("post", 0)
                current, current_doc = candidate_from_capture(post, inputs)
                check(current == candidate and current_doc == original, "drift-detected")
                validate_new_rows(post, inputs, candidate, original)
                check(post["rows:DemoPublicationEvent"] == [row], "payload-invalid")
                new_rows = {"events": post["rows:DemoPublicationEvent"], "release": None}
            elif inputs["mode"] == "publish":
                validate_new_rows(passes[0], inputs, candidate, original)
                validation = passes[0]["rows:DemoPublicationEvent"][0]
                events, release = construct_release(inputs, candidate, original, validation, now())
                for event in events:
                    perform("insert:DemoPublicationEvent", event)
                perform("insert:DemoPublishedCatalog", release)
                post = acquire("post", 0)
                current, current_doc = candidate_from_capture(post, inputs)
                check(current == candidate and current_doc == original, "review-stale")
                validate_new_rows(post, inputs, candidate, original, stage="post-publish")
                check(post["rows:DemoPublicationEvent"] == [validation] + events
                      and post["rows:DemoPublishedCatalog"] == [release], "payload-invalid")
                new_rows = {"events": post["rows:DemoPublicationEvent"],
                            "release": post["rows:DemoPublishedCatalog"][0]}
            else:
                validate_new_rows(passes[0], inputs, candidate, original)
                new_rows = {"events": passes[0]["rows:DemoPublicationEvent"],
                            "release": passes[0]["rows:DemoPublishedCatalog"][0]
                            if passes[0]["rows:DemoPublishedCatalog"] else None}
            if inputs["mode"] in ("validate-current", "publish"):
                state(1)
                gate()  # Parent rechecks all protected inputs/custody before COMMIT.
                perform("commit")
                transaction_deadline = None
                state(0)
            else:
                rollback()
        gate()  # Final independent parent validation, no human waiting.
    except BaseException as exc:  # noqa: BLE001 -- Roll back owned work on cancellation.
        code = failure_code(exc)
        if inputs["mode"] == "install" and new_rows["acknowledged_ddl"] > 0:
            code = "partial-ddl"
    finally:
        cleanup = True
        context = None
        try:
            send({"type": "cleanup"})
            if session is not None:
                try:
                    if active and not commit_attempted:
                        rollback()
                    elif commit_attempted and not idle_confirmed:
                        # This cannot establish noncommit after possible COMMIT.
                        try:
                            rollback()
                        except BaseException:  # noqa: BLE001 -- Cannot establish noncommit.
                            cleanup_code = "rollback-unconfirmed"
                finally:
                    session.close()
                    closed = True
        except BaseException as exc:  # noqa: BLE001 -- Preserve redacted cleanup outcome.
            cleanup_code = failure_code(exc)
        if commit_attempted and (code is not None or cleanup_code is not None or not idle_confirmed):
            code = "commit-outcome-unknown"
        elif cleanup_code is not None:
            code = code or cleanup_code
        try:
            send({"type": "finished", "result": {
                "code": code, "cleanup_code": cleanup_code, "candidate": candidate,
                "new_rows": new_rows, "commit_attempted": commit_attempted,
                "commit_acknowledged": commit_acknowledged,
                "rollback_confirmed": rollback_confirmed, "idle_confirmed": idle_confirmed,
                "closed": closed, "identity_comparisons": identity_comparisons,
            }})
        finally:
            channel.close()


def _parent_gate(inputs, captures, candidate, new_rows):
    """Revalidate actual observations before authorizing a worker COMMIT."""
    from demo_publication import validate_new_rows

    passes = captures["main"]
    check(len(passes) == 2 and passes[0] == passes[1], "drift-detected")
    expected, original = candidate_from_capture(passes[0], inputs)
    check(expected == candidate, "drift-detected")
    phase = inputs["mode"]
    if phase == "install":
        check(new_rows["acknowledged_ddl"] == 7
              and new_rows["pre_install_passes"] == captures["pre"]
              and len(captures["pre"]) == 2 and captures["pre"][0] == captures["pre"][1],
              "partial-ddl")
        candidate_from_capture(captures["pre"][0], inputs, installed=False)
        validate_new_rows(passes[0], inputs, expected, original)
        check(new_rows["installed_capture"] == passes[0])
    elif phase in ("validate-current", "publish"):
        check(len(captures["post"]) == 1, "payload-invalid")
        post = captures["post"][0]
        post_candidate, post_original = candidate_from_capture(post, inputs)
        check(post_candidate == expected and post_original == original, "drift-detected")
        validate_new_rows(post, inputs, expected, original,
                          stage="post-publish" if phase == "publish" else phase)
        check(new_rows["events"] == post["rows:DemoPublicationEvent"]
              and new_rows["release"] == (post["rows:DemoPublishedCatalog"][0]
                                         if post["rows:DemoPublishedCatalog"] else None))
        if phase == "validate-current":
            event = decode(bytes.fromhex(new_rows["events"][0]["event_bytes"]), 32768)
            check(new_rows["events"] == [validation_row(inputs, expected, passes,
                                                       event["occurred_at_utc"])])
        else:
            check(post["rows:DemoPublicationEvent"][0] == passes[0]["rows:DemoPublicationEvent"][0])
    else:
        validate_new_rows(passes[0], inputs, expected, original)
        check(new_rows["events"] == passes[0]["rows:DemoPublicationEvent"]
              and new_rows["release"] == (passes[0]["rows:DemoPublishedCatalog"][0]
                                         if passes[0]["rows:DemoPublishedCatalog"] else None))
    for post in captures["post"]:
        # Includes complete old rows AND old/new metadata, not just advertised hashes.
        for operation, rows in passes[0].items():
            if operation not in ("count:DemoPublicationEvent", "rows:DemoPublicationEvent",
                                 "count:DemoPublishedCatalog", "rows:DemoPublishedCatalog"):
                check(post[operation] == rows, "drift-detected")


def supervise(inputs, deadline, custody, cli_runner=None, session_factory=None):
    """One bounded worker/group; incremental framing cannot block the watchdog."""
    import multiprocessing

    from adapters.demo_publication_odbc import PASS, PRE_PASS

    context = multiprocessing.get_context("fork")
    parent, child = context.Pipe(duplex=True)
    process = context.Process(target=worker, args=(
        child, inputs, deadline - 5, cli_runner, session_factory,
        (custody.ledger_fd, custody.directory_fd, parent.fileno())))
    result = {
        "code": "sql-failed", "cleanup_code": None, "closed": False,
        "worker_dead": False, "commit_attempted": False, "commit_acknowledged": False,
        "rollback_confirmed": False, "idle_confirmed": False,
    }
    captures = {"pre": [], "main": [], "post": []}
    dispatches, active, charged = [], None, {}
    cleanup = gate_approved = False
    end = min(deadline - 5, time.monotonic() + 5)
    process.start()
    child.close()
    os.set_blocking(parent.fileno(), False)
    buffer, expected = bytearray(), None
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
                ready, _, _ = select.select([parent.fileno()], [], [], min(0.1, remaining))
                if ready:
                    chunk = os.read(parent.fileno(), 65536)
                    check(bool(chunk), "sql-failed")
                    check(len(buffer) + len(chunk) <= 2 * 1024 * 1024 + 65540,
                          "bounds-exceeded")
                    buffer.extend(chunk)
                    continue
                check(process.is_alive(), "sql-failed")
                continue
            kind = message["type"]
            if kind == "dispatch":
                exact(message, "type operation sql_sha256 started_at_utc cleanup context")
                check(active is None and len(dispatches) < 640, "bounds-exceeded")
                operation = message["operation"]
                statement = _statement(inputs, operation)
                check(message["sql_sha256"] == (sha(statement.encode("ascii")) if statement else None)
                      and type(message["cleanup"]) is bool, "artifact-mismatch")
                if cleanup:
                    check(message["cleanup"] and operation in ("rollback", "state"),
                          "request-invalid")
                else:
                    check(not message["cleanup"], "request-invalid")
                active = {
                    "operation": operation, "sql_sha256": message["sql_sha256"],
                    "started_at_utc": message["started_at_utc"],
                    "completed_at_utc": None, "code": None,
                }
                dispatches.append(active)
                context_value = message["context"]
                if operation == "commit":
                    check(gate_approved, "approval-denied")
                    result["commit_attempted"] = True  # Before acknowledging possible dispatch.
                allowed, code = True, None
                if not cleanup:
                    try:
                        custody.recheck()
                        check_window(inputs["permit"], inputs["owner"])
                    except BaseException as exc:  # noqa: BLE001 -- Deny normal dispatch, allow cleanup.
                        allowed, code = False, failure_code(exc)
                parent.send_bytes(canonical({"allow": allowed, "code": code}))
                if not allowed:
                    active["code"] = code
                    active["completed_at_utc"] = now()
                    active = None
                if not cleanup:
                    seconds = 30 if operation in ("identity-cli", "connect") else 15
                    end = min(deadline - 5, time.monotonic() + seconds + 0.5)
            elif kind == "returned":
                exact(message, "type operation rows completed_at_utc code")
                check(active is not None and active["operation"] == message["operation"],
                      "request-invalid")
                active.update(completed_at_utc=message["completed_at_utc"], code=message["code"])
                if context_value is not None:
                    check(type(context_value) is list and len(context_value) == 2)
                    group, index = context_value
                    check(group in captures and type(index) is int
                          and 0 <= index < (1 if group == "post" else 2))
                    if len(captures[group]) == index:
                        captures[group].append({})
                    check(index < len(captures[group]))
                    observation = captures[group][index]
                    operations = PRE_PASS if group == "pre" else PASS
                    check(len(observation) < len(operations)
                          and message["operation"] == operations[len(observation)])
                    if message["rows"] is not None:
                        key = (group, index)
                        charged[key] = charged.get(key, 0) + len(canonical(message["rows"]))
                        check(charged[key] <= 768 * 1024, "bounds-exceeded")
                        observation[message["operation"]] = message["rows"]
                if message["operation"] == "commit" and message["code"] is None:
                    result["commit_acknowledged"] = True
                active = None
            elif kind == "identity":
                exact(message, "type comparisons")
                result["identity_comparisons"] = message["comparisons"]
            elif kind == "gate":
                exact(message, "type candidate new_rows")
                allowed, code = True, None
                try:
                    check(not cleanup and active is None, "request-invalid")
                    _parent_gate(inputs, captures, message["candidate"], message["new_rows"])
                    custody.recheck()
                    check_window(inputs["permit"], inputs["owner"])
                    result.update(candidate=message["candidate"], new_rows=message["new_rows"])
                    gate_approved = True
                except BaseException as exc:  # noqa: BLE001 -- Deny commit on any admission failure.
                    allowed, code = False, failure_code(exc)
                parent.send_bytes(canonical({"allow": allowed, "code": code}))
            elif kind == "cleanup":
                exact(message, "type")
                check(not cleanup, "request-invalid")
                cleanup = True
                if active is not None:  # Identity/connect may have raised before return.
                    active.update(completed_at_utc=now(), code="sql-failed")
                    active = None
                end = min(deadline, time.monotonic() + 5)
            elif kind == "finished":
                exact(message, "type result")
                check(cleanup, "request-invalid")
                reported = message["result"]
                # Parent-observed COMMIT dispatch cannot be erased by the worker.
                possible = result["commit_attempted"] or reported["commit_attempted"]
                result.update(reported)
                result["commit_attempted"] = possible
                break
            else:
                raise PublicationError("request-invalid")
        process.join(max(0, min(1, deadline - time.monotonic())))
        check(not process.is_alive() and process.exitcode == 0, "cleanup-failed")
        result["worker_dead"] = True
    except BaseException as exc:  # noqa: BLE001 -- Supervise cancellation and process death.
        result["code"] = failure_code(exc)
    finally:
        if process.is_alive():
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            process.terminate()
            process.join(0.2)
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if process.is_alive():
                process.kill()
                process.join(0.5)
            result.update(cleanup_code="cleanup-failed", closed=False)
        result["worker_dead"] = not process.is_alive()
        parent.close()
        if result["worker_dead"]:
            result["worker_exitcode"] = process.exitcode
            process.close()
        else:
            result["_unreaped_process"] = process
        if active is not None:
            active.update(completed_at_utc=now(), code=result["code"] or "sql-failed")
        result["dispatches"] = dispatches
        result["passes"] = captures["main"]
        if inputs["mode"] == "install":
            rows = result.setdefault("new_rows", {
                "acknowledged_ddl": 0, "pre_install_passes": captures["pre"],
                "installed_capture": None})
            # Retain actual acknowledgements even if the worker died mid-DDL.
            rows["acknowledged_ddl"] = sum(
                d["code"] is None and d["completed_at_utc"] is not None
                and (d["operation"].startswith("ddl:")
                     or d["operation"] == "insert:DemoPublicationExtension") for d in dispatches)
            rows["pre_install_passes"] = captures["pre"]
        if result["commit_attempted"] and (result["code"] is not None
                                          or not result.get("closed")
                                          or not result.get("idle_confirmed")):
            result["code"] = "commit-outcome-unknown"
    return result


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if "--allow-demo-publication" not in arguments:
        outcome = PublicationOutcome("disabled", code="disabled")
    else:
        fields = {"--allow-demo-publication": 0, "--mode": 1, "--config": 1, "--permit": 1}
        values, valid, index = {}, True, 0
        while index < len(arguments):
            option = arguments[index]
            if type(option) is not str or option not in fields or option in values:
                valid = False
                break
            width = fields[option]
            if width:
                if index + 1 >= len(arguments) or type(arguments[index + 1]) is not str:
                    valid = False
                    break
                values[option] = arguments[index + 1]
            else:
                values[option] = True
            index += width + 1
        if not valid or set(values) != set(fields) or values.get("--mode") not in MODES:
            outcome = PublicationOutcome("rejected", code="request-invalid")
        else:
            outcome = run(enabled=True, mode=values["--mode"],
                          config_path=values["--config"], permit_path=values["--permit"])
    raw = json.dumps(outcome.to_dict(), sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    if len(raw.encode("ascii")) > 4096:
        outcome = PublicationOutcome("failed", code="bounds-exceeded")
        raw = json.dumps(outcome.to_dict(), ensure_ascii=True, separators=(",", ":"))
    print(raw)
    return 0 if outcome.code is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
