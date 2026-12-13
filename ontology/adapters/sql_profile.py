"""Driver-free I2 transport contracts. Nothing here opens a connection.

Only explicitly injected synthetic clients are admitted by this package. A mock
permit is NOT authentication, delegated OBO, SQL permissions or durability proof.
Real transport/identity qualification and governed routine deployment are outside
I2. Do not wrap the local SQLite store or delegated_sql's live connector here.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Protocol

from operational_records import OperationalError, require


AUTHORITY = "https://login.microsoftonline.us"
SQL_SCOPE = "https://database.usgovcloudapi.net/.default"


@dataclass(frozen=True)
class GovernmentDatabaseProfile:
    """Protected configuration, never a request/catalog/model-selected profile.

    The suffix is a type check, not permission: exact (host, database) membership
    in a separately supplied immutable allowlist is also mandatory. No defaults,
    environment discovery, connection strings or credential chain exist.
    """

    host: str = field(repr=False)
    database: str = field(repr=False)
    authority: str
    scope: str
    encrypt: bool
    trust_server_certificate: bool
    hostname_validation: bool

    def validate(self, allowlist: frozenset[tuple[str, str]]) -> None:
        require(type(allowlist) is frozenset and 1 <= len(allowlist) <= 8,
                "profile-denied")
        require(type(self.host) is str and re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.high-database\.fabric\.microsoft\.us",
            self.host, re.ASCII,
        ) is not None, "profile-denied")
        require(type(self.database) is str and 1 <= len(self.database) <= 128
                and re.fullmatch(r"[A-Za-z0-9_-]+", self.database, re.ASCII) is not None,
                "profile-denied")
        require((self.host, self.database) in allowlist, "profile-denied")
        require(self.authority == AUTHORITY and self.scope == SQL_SCOPE
                and self.encrypt is True and self.trust_server_certificate is False
                and self.hostname_validation is True, "profile-denied")


class SqlSession(Protocol):
    """One serialized, rollbackable transaction; never autocommit.

    fetch must bound allocation at max_rows (not fetchall then slice), including
    binary columns at 1 MiB each. Overflow raises; no truncated success.
    execute returns affected rows. Parameters are bound, never interpolated.
    begin must establish SERIALIZABLE and deadline/cancellation handling.
    commit returns True ONLY for confirmed commit; ANY other outcome is UNKNOWN.
    rollback may be called after ambiguous commit; it does not prove rollback.
    Normalize UUID columns to canonical lowercase strings, binary columns to
    bytes, counters to exact ints and bits to bool/0/1 at this injected boundary.
    No implicit driver-specific coercion is performed by the repository.
    """

    def fetch(self, sql: str, parameters: tuple[Any, ...], *,
              max_rows: int) -> tuple[tuple[Any, ...], ...]: ...
    def execute(self, sql: str, parameters: tuple[Any, ...]) -> int: ...
    def commit(self) -> bool: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class SyntheticSqlClient(Protocol):
    """Future real clients deliberately cannot opt in via a default connector."""

    def begin_synthetic(
        self, profile: GovernmentDatabaseProfile, *, isolation: str,
        timeout_seconds: int,
    ) -> SqlSession: ...


def begin(
    client: SyntheticSqlClient | None, profile: GovernmentDatabaseProfile,
    allowlist: frozenset[tuple[str, str]],
) -> SqlSession:
    profile.validate(allowlist)
    require(client is not None, "storage-unavailable")
    try:
        return client.begin_synthetic(profile, isolation="SERIALIZABLE", timeout_seconds=15)
    except Exception:
        raise OperationalError("storage-unavailable") from None
