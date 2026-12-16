"""Explicit isolated current-state demo read CLI; no alternate modes."""

import json
import os
import sys


def main(argv=None):
    # Parse before importing reader/dependencies; never echo arguments or paths.
    arguments = list(sys.argv[1:] if argv is None else argv)
    allowed = {"--allow-demo-read": 0, "--config": 1, "--admission": 1}
    values, invalid = {}, False
    index = 0
    while index < len(arguments):
        option = arguments[index]
        if type(option) is not str or option not in allowed or option in values:
            invalid = True
            break
        width = allowed[option]
        if width:
            if index + 1 >= len(arguments):
                invalid = True
                break
            value = arguments[index + 1]
            if type(value) is not str or not os.path.isabs(value) or os.path.normpath(value) != value:
                invalid = True
                break
            values[option] = value
        else:
            values[option] = True
        index += width + 1
    limitations = [
        "synthetic-current-state-only", "one-synthetic-group-only",
        "draft-not-publication-or-authority", "not-gold-readiness",
        "no-schedule-impact", "no-source-history", "instances-historical-proof-missing",
        "historical-session-closure-unproven", "write-hold-remains",
    ]
    summary = {
        "mode": "i2-demo-current-state-read", "outcome": "disabled", "run_id": None,
        "code": "disabled", "evidence_sha256": None, "limitations": limitations,
        "counts": {}, "snapshot": None, "quantity": None,
    }
    # Absent opt-in remains entirely side-effect-free, including malformed input.
    if "--allow-demo-read" in arguments:
        if invalid or set(values) != set(allowed):
            summary.update(outcome="rejected", code="request-invalid")
        else:
            try:
                from demo_read import consume, public_summary
                summary = public_summary(consume(
                    enabled=True, config_path=values["--config"],
                    admission_path=values["--admission"]))
            except BaseException:  # noqa: BLE001 -- CLI must redact unexpected failures and cancellation.
                summary.update(outcome="read-failed", code="sql-failed")
    raw = json.dumps(summary, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    if len(raw.encode("ascii")) > 4096:
        summary.update(outcome="read-failed", code="bounds-exceeded",
                       counts={}, snapshot=None, quantity=None)
        raw = json.dumps(summary, ensure_ascii=True, separators=(",", ":"))
    print(raw)
    return 0 if summary["outcome"] == "consumed-current-state-only" else 1


if __name__ == "__main__":
    raise SystemExit(main())
