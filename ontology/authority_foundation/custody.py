"""Restricted local diagnostic sink; independent custody supplies its location.

This is not a frontier, authorization permit or recovery journal. Loss/failure
cannot be repaired by accepting an old authority observation.
"""

import asyncio
import os
from pathlib import Path

from .contracts import canonical, require


class FileAudit:
    """Append and fsync safe diagnostics only, no raw exception or identity data."""

    def __init__(self, path: Path):
        self.path = path

    async def __call__(self, record):
        require(set(record) == {"correlation_id", "operation_id", "stage", "result", "events"},
                503, "audit-unavailable")
        raw = canonical(record, 8191) + b"\n"

        def append():
            descriptor = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            try:
                require(os.write(descriptor, raw) == len(raw), 503, "audit-unavailable")
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            parent = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)

        await asyncio.to_thread(append)
