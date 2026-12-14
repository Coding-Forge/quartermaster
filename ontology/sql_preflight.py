"""Explicit operator-only SQL metadata preflight; never part of API startup."""

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    # Do not let argparse echo invalid arguments (which may contain private data).
    parser = argparse.ArgumentParser(
        description=__doc__, exit_on_error=False, allow_abbrev=False,
    )
    parser.add_argument("--allow-operator-preflight", action="store_true")
    parser.add_argument("--config")
    arguments = list(sys.argv[1:] if argv is None else argv)
    # Admission precedes optional imports, configuration access and identity work.
    if "--allow-operator-preflight" not in arguments:
        print('{"success":false,"code":"disabled","completed_probes":[]}')
        return 1
    try:
        args, extra = parser.parse_known_args(arguments)
        if extra or not args.config:
            raise ValueError
    except (argparse.ArgumentError, ValueError):
        print('{"success":false,"code":"config-invalid","completed_probes":[]}')
        return 1

    from adapters.operator_sql_preflight import run_preflight

    result = run_preflight(
        allow_operator_preflight=args.allow_operator_preflight,
        config_path=args.config,
    )
    print(result.to_json())
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
