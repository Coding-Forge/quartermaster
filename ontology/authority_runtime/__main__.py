"""Inert entry point, including help/version without optional runtime imports."""

import sys
from collections.abc import Sequence

from . import __version__


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--help"]:
        print("authority-witness --config ABSOLUTE_FILE\n"
              "authority-witness --help | --version\n"
              "Production launch blocked pending reviewed trusted integration.")
        return 0
    if args == ["--version"]:
        print("authority-witness " + __version__)
        return 0
    if len(args) != 2 or args[0] != "--config":
        print("invalid-arguments", file=sys.stderr)
        return 2
    try:
        from .launcher import main as launch

        return launch(args)
    except (ImportError, OSError):
        print("runtime-prerequisite-unavailable", file=sys.stderr)
        return 3
    except BaseException:
        print("launch-refused", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
