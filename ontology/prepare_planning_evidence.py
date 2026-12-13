"""Explicit offline input preparation; --config contains operator-supplied mock policies.

See planning_evidence's module docstring for the strict version 1.0.0 config
envelope. All paths are explicit; no environment configuration is loaded.
Normal output contains only a safe receipt, never the projected inputs.
"""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from planning_evidence import (
    PreparationError, load_preparation_config, prepare_planning_evidence,
)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default echoes user-controlled values and filesystem paths.
        raise PreparationError("invalid-config")


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--allow-test-identities", action="store_true")
    try:
        args = parser.parse_args(argv)
        if not args.allow_test_identities:
            raise PreparationError("invalid-config")
        config = load_preparation_config(args.config)
        receipt = prepare_planning_evidence(
            store=args.store, actor=config.actor, access=config.access,
            expected_assignment=config.expected_assignment, source_id=config.source_id,
            expected_snapshot=config.expected_snapshot, output_dir=args.output_dir,
        )
    except PreparationError as error:
        print(json.dumps({"code": error.code, "message": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(asdict(receipt), sort_keys=True, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
