"""Offline-only source metadata entrypoint.

Live source qualification and a separate read permit have not been established.
This module intentionally provides no credential, driver, SQL, or file-writing
path until those gates are completed and authorized.
"""

from __future__ import annotations

import sys
from typing import Any, Callable


class OperatorSourceError(Exception):
    """A fixed, sanitized source-reader failure."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def capture(
    *,
    enabled: bool = False,
    binding: Any = None,
    cli_runner: Callable | None = None,
    connector: Callable | None = None,
) -> None:
    """Fail closed: no source capture is available in this offline checkpoint."""
    if enabled is not True:
        raise OperatorSourceError("SOURCE_READER_DISABLED")
    raise OperatorSourceError("SOURCE_LIVE_CAPTURE_UNQUALIFIED")


def main() -> int:
    print("SOURCE_LIVE_CAPTURE_UNQUALIFIED", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
