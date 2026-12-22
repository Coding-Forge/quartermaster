"""Source-only profile and secure local operator binding configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Literal

from adapters import operator_sql_preflight as preflight


SOURCE_ID = "saleslt-mirror"
SOURCE_DATABASE = "ingots"
SOURCE_HOST_SUFFIX = ".high-datawarehouse.fabric.microsoft.us"
SOURCE_SQL_SCOPE = "https://database.usgovcloudapi.net/.default"


@dataclass(frozen=True, repr=False)
class SourceDatabaseProfile:
    """Source-only endpoint settings; deliberately unrelated to target profiles."""

    host: str = field(repr=False)
    database: str = field(repr=False)
    source_id: str
    authority: str
    scope: str
    encrypt: bool
    trust_server_certificate: bool
    hostname_validation: bool

    def validate(self, allowlist: frozenset[tuple[str, str, str]]) -> None:
        _validate_source_profile(self, allowlist)


@dataclass(frozen=True, repr=False)
class SourceOperatorBinding:
    profile: SourceDatabaseProfile = field(repr=False)
    allowlist: frozenset[tuple[str, str, str]] = field(repr=False)
    expected_tenant_id: str = field(repr=False)
    expected_subscription_id: str = field(repr=False)

    def __repr__(self) -> str:
        return "SourceOperatorBinding(<protected>)"


class SourceBindingError(Exception):
    """Only fixed, non-sensitive source-binding codes cross this boundary."""

    def __init__(self, code: Literal[
        "SOURCE_ENDPOINT_BINDING_INVALID", "SOURCE_ENDPOINT_BINDING_ABSENT",
    ]):
        self.code = code
        super().__init__(code)


def _source_host_valid(host: Any) -> bool:
    if type(host) is not str:
        return False
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    return re.fullmatch(
        label + re.escape(SOURCE_HOST_SUFFIX), host, flags=re.ASCII,
    ) is not None


def _validate_source_profile(
    profile: SourceDatabaseProfile,
    allowlist: frozenset[tuple[str, str, str]],
) -> None:
    if type(profile) is not SourceDatabaseProfile:
        raise ValueError
    if (type(allowlist) is not frozenset or len(allowlist) != 1
            or type(profile.host) is not str
            or type(profile.database) is not str
            or type(profile.source_id) is not str
            or type(profile.authority) is not str
            or type(profile.scope) is not str
            or type(profile.encrypt) is not bool
            or type(profile.trust_server_certificate) is not bool
            or type(profile.hostname_validation) is not bool):
        raise ValueError
    if (not _source_host_valid(profile.host)
            or profile.database != SOURCE_DATABASE
            or profile.source_id != SOURCE_ID):
        raise ValueError
    if profile.authority != "https://login.microsoftonline.us":
        raise ValueError
    if profile.scope != SOURCE_SQL_SCOPE:
        raise ValueError
    if (profile.encrypt is not True
            or profile.trust_server_certificate is not False
            or profile.hostname_validation is not True):
        raise ValueError
    for entry in allowlist:
        if (type(entry) is not tuple or len(entry) != 3
                or any(type(value) is not str for value in entry)
                or not _source_host_valid(entry[0])
                or entry[1] != SOURCE_DATABASE
                or entry[2] != SOURCE_ID):
            raise ValueError
    if (profile.host, profile.database, profile.source_id) not in allowlist:
        raise ValueError


def load_source_config(path: str | None) -> SourceOperatorBinding:
    """Load a separately typed, owner-only source binding from ontology/.local."""
    if path is None:
        raise SourceBindingError("SOURCE_ENDPOINT_BINDING_ABSENT")
    try:
        # Reuse the pinned-root, no-follow owner-only reader and strict JSON
        # decoder shared with the target preflight; source fields stay isolated.
        data = preflight._json(preflight._read_config(path))
        allowlist_data = data.get("source_allowlist")
        if allowlist_data is None or allowlist_data == []:
            raise SourceBindingError("SOURCE_ENDPOINT_BINDING_ABSENT")
        if set(data) != {
            "source_profile", "source_allowlist",
            "expected_tenant_id", "expected_subscription_id",
        }:
            raise ValueError
        profile_data = data["source_profile"]
        string_fields = {
            "host", "database", "source_id", "authority", "scope",
        }
        bool_fields = {
            "encrypt", "trust_server_certificate", "hostname_validation",
        }
        if (type(profile_data) is not dict
                or set(profile_data) != string_fields | bool_fields
                or not all(type(profile_data[key]) is str for key in string_fields)
                or not all(type(profile_data[key]) is bool for key in bool_fields)):
            raise ValueError
        if type(allowlist_data) is not list or len(allowlist_data) != 1:
            raise ValueError
        allowed: set[tuple[str, str, str]] = set()
        for entry in allowlist_data:
            if (type(entry) is not dict or set(entry) != {
                    "host", "database", "source_id",
            } or not all(type(value) is str for value in entry.values())):
                raise ValueError
            allowed.add((entry["host"], entry["database"], entry["source_id"]))
        if len(allowed) != len(allowlist_data):
            raise ValueError
        profile = SourceDatabaseProfile(**profile_data)
        binding = SourceOperatorBinding(
            profile=profile,
            allowlist=frozenset(allowed),
            expected_tenant_id=preflight._uuid(data["expected_tenant_id"]),
            expected_subscription_id=preflight._uuid(data["expected_subscription_id"]),
        )
        profile.validate(binding.allowlist)
        return binding
    except SourceBindingError:
        raise
    except Exception:
        raise SourceBindingError("SOURCE_ENDPOINT_BINDING_INVALID") from None
