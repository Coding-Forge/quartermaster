"""Default-off, separately permitted fixed-artifact SI2 operator tool.

Not an application startup path. Offline implementation is not live approval.
"""

import argparse
import signal
import sys


class _RedactedParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if "--allow-operator-initialization" not in arguments:
        print('{"version":"1","disposition":"BLOCKED_BEFORE_DDL","code":"disabled"}')
        return 1
    parser = _RedactedParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--allow-operator-initialization", action="store_true")
    parser.add_argument("--mode", choices=("read", "initialize"), required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--read-permit", required=True)
    parser.add_argument("--ddl-permit")
    parser.add_argument("--custody-directory", required=True)
    try:
        # Reject repeats as well as unknown arguments; never echo their values.
        switches = ("--allow-operator-initialization", "--mode", "--config",
                    "--read-permit", "--ddl-permit", "--custody-directory")
        for switch in switches:
            if sum(arg == switch or arg.startswith(switch + "=") for arg in arguments) > 1:
                raise ValueError
        args, extra = parser.parse_known_args(arguments)
        if extra:
            raise ValueError
    except (argparse.ArgumentError, ValueError):
        print('{"version":"1","disposition":"BLOCKED_BEFORE_DDL","code":"request-invalid"}')
        return 1
    from adapters.operator_initialization import run_initialization

    def stop(signum, frame):
        raise KeyboardInterrupt

    # SIGINT already raises KeyboardInterrupt. Do the same for operator SIGTERM
    # so the bounded stop/custody path runs instead of abandoning child groups.
    previous = signal.signal(signal.SIGTERM, stop)
    try:
        result = run_initialization(
            enabled=args.allow_operator_initialization, mode=args.mode,
            config_path=args.config, read_permit_path=args.read_permit,
            ddl_permit_path=args.ddl_permit, custody_directory=args.custody_directory,
        )
    finally:
        signal.signal(signal.SIGTERM, previous)
    print(result.to_json())
    return 0 if (result.code is None and result.capture_complete
                 and result.closure_confirmed) else 1


if __name__ == "__main__":
    raise SystemExit(main())
