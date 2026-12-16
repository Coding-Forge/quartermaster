"""Explicit, finite draft/demo operator CLI. Disabled before imports or file I/O."""

import argparse
import json
import sys


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError


def envelope(mode=None, code="request-invalid", outcome="not-applied", run_id=None):
    return {"mode": mode, "run_id": run_id, "code": code, "outcome": outcome,
            "counts": {}, "manifest_sha256": None, "evidence_sha256": None}


def worker(channel, arguments):
    import os
    import resource
    import signal

    os.setsid()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        from demo_population_operator import run
        value = run(**arguments, progress=channel.send)
    except BaseException:
        value = envelope(code="sql-failed")
    try:
        channel.send(value)
    finally:
        channel.close()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--allow-demo-population" not in argv:
        print(json.dumps(envelope(code="disabled", outcome="disabled"), separators=(",", ":")))
        return 1
    parser = Parser(add_help=False, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--allow-demo-population", action="store_true")
    parser.add_argument("--mode", required=True, choices=(
        "validate", "inspect", "migrate", "definitions", "instances", "verify",
        "recover-migration"))
    parser.add_argument("--manifest", required=True)
    for name in ("config", "permit", "custody-directory"):
        parser.add_argument("--" + name)
    try:
        for switch in ("--allow-demo-population", "--mode", "--manifest",
                       "--config", "--permit", "--custody-directory"):
            if sum(arg == switch or arg.startswith(switch + "=") for arg in argv) > 1:
                raise ValueError
        args, extra = parser.parse_known_args(argv)
        if extra:
            raise ValueError
        private = (args.config, args.permit, args.custody_directory)
        if not (all(v is None for v in private) if args.mode == "validate" else
                all(v is not None for v in private)):
            raise ValueError
    except (ValueError, argparse.ArgumentError):
        value = envelope()
    else:
        import multiprocessing
        import os
        import signal
        import time

        # A separate bounded process can be stopped even inside a native call.
        # An abandoned dispatched intent remains a target-wide ledger latch.
        context = multiprocessing.get_context("fork")
        receiving, sending = context.Pipe(duplex=False)
        arguments = {
            "enabled": True, "mode": args.mode, "manifest_path": args.manifest,
            "config_path": args.config, "permit_path": args.permit,
            "custody_directory": args.custody_directory,
        }
        process = context.Process(target=worker, args=(sending, arguments))
        run_id = None
        value = envelope(args.mode, code="timeout", outcome="unknown")
        deadline = time.monotonic() + 179

        def stop(*_):
            raise KeyboardInterrupt

        previous = signal.signal(signal.SIGTERM, stop)
        try:
            process.start()
            sending.close()
            while time.monotonic() < deadline:
                if receiving.poll(min(0.1, max(0, deadline - time.monotonic()))):
                    message = receiving.recv()
                    if set(message) == {"run_id"}:
                        run_id = message["run_id"]
                    else:
                        value = message
                        break
                if not process.is_alive() and not receiving.poll():
                    value = envelope(args.mode, code="sql-failed", outcome="unknown",
                                     run_id=run_id)
                    break
            else:
                value["run_id"] = run_id
        except KeyboardInterrupt:
            value = envelope(args.mode, code="cancelled", outcome="unknown", run_id=run_id)
        except EOFError:
            value = envelope(args.mode, code="sql-failed", outcome="unknown", run_id=run_id)
        finally:
            if process.pid is not None:
                if process.is_alive():
                    # The child creates its own group before identity/CLI work.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        process.kill()
                process.join(timeout=1)
            receiving.close()
            signal.signal(signal.SIGTERM, previous)
    print(json.dumps(value, separators=(",", ":"), ensure_ascii=True))
    return 0 if value["code"] is None and (
        value["outcome"] in ("validated", "inspected", "verified") or
        value["mode"] == "recover-migration" and value["outcome"] == "committed-unverified"
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
