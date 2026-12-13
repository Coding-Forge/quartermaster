"""Closed I2 SQL capability/authority and retained-format contracts.

SUPPORTED: one I1 six-record group; mock published-release baseline import;
explicit first assignment; immutable snapshot/dataset registration and seal;
explicit binding/rebinding bundled with each whole-group append; current-pin
validation; consistent bounded inspection; exact same-request receipt lookup;
pure synthetic reconciliation and artifact/upgrade preflight.

REFUSED: arbitrary graph/SQL, authenticated use, draft editing/review/publication,
retirement, reassignment/unassignment/unbind, withdrawal, deletion/redaction,
external payloads, other groups/contracts, partial writes, paging/latest,
automatic replay/retry, bootstrap of StoreState, schema activation/downgrade,
recovery/unfencing, actual migration or any DDL execution. Read paths still
reject retired/unassigned/unbound/withdrawn/fenced state supplied by a future
qualified authority. Refusal is intentional, not omission of those dependencies.
"""

from dataclasses import dataclass
from typing import Protocol

from operational_history import GroupCommand, _counter, _uuid
from operational_records import canonical_bytes, digest, require


PHYSICAL_VERSION = "i2-direct-dependency-1"
FORMAT = "i1-canonical-json-0.1.0"
SUPPORTED_OPERATIONS = frozenset({
    "append-direct-dependency-group", "inspect-direct-dependency",
    "lookup-direct-dependency-receipt", "rehearse-synthetic-manifest",
})


def require_operation(operation: str) -> None:
    require(operation in SUPPORTED_OPERATIONS, "contract-unsupported")


@dataclass(frozen=True)
class Selection:
    """Explicit governed selection; every counter has its own CAS.

    expected_assignment=0 permits first assignment ONLY if import_release=True.
    Existing assignments are never silently changed. expected_binding=0 permits
    first binding; every append explicitly binds the proposed exact dataset.
    import_release means mock baseline import, never publication/approval.
    """

    namespace_uid: str
    use_case_uid: str
    binding_uid: str
    expected_catalog_revision: int
    expected_assignment_revision: int
    expected_binding_revision: int
    import_release: bool = False

    def __post_init__(self) -> None:
        _uuid(self.namespace_uid)
        _uuid(self.use_case_uid)
        _uuid(self.binding_uid)
        _counter(self.expected_catalog_revision, 1)
        _counter(self.expected_assignment_revision)
        _counter(self.expected_binding_revision)
        require(type(self.import_release) is bool)

    def document(self) -> dict:
        return dict(self.__dict__)


def sql_request_hash(command: GroupCommand, selection: Selection) -> str:
    """Independent receipt hash, not I1 change/content/dataset/release hashes."""
    from operational_history import request_hash

    return digest({
        "domain": "ontology-i2-sql-request-v1",
        "operation": "append-direct-dependency-group",
        "i1_request_hash": request_hash(command),
        "selection": selection.document(),
    })


class CurrentAdmission(Protocol):
    """Trusted current synthetic policy; must raise/deny on missing scope.

    Check catalog/source/history AND all program/data scope, publisher selection
    permission and current/proposed targets. No stored handle grants admission.
    Return exact operation hash only on complete admission. Called inside the
    locked transaction and again before data/success delivery.
    """

    def admit(self, *, operation: str, operation_hash: str, actor_ref: str,
              generation: str, selection: Selection, group: bytes | None) -> str: ...


class AuthorityFence(Protocol):
    """Independent authority, not a row read from the restored database.

    check must verify complete current authority through an independently trusted
    watermark with NO unresolved intents/tail; deny missing journal/current
    policy/recovery reconciliation. prepare must durably fence visibility and
    journal exact intent BEFORE SQL commit. acknowledge verifies SQL outcome and
    durably records it BEFORE success. On uncertainty remain fenced.
    No mock implements durability or proves permissions.
    """

    def check(self, generation: str) -> bool: ...
    def prepare(self, generation: str, request_id: str, intent: bytes,
                intent_hash: str) -> str:
        """Retain reconstructable canonical intent AND digest, not a hash alone.

        The independent journal covers all authority transitions, including
        revocation/retirement/withdrawal/recovery performed outside this bounded
        package. A gap-free acknowledgement/current policy is required by check.
        """
        ...
    def acknowledge(self, ticket: str, change_hash: str) -> bool: ...
    def aborted(self, ticket: str) -> bool:
        """Only after confirmed rollback; failure leaves the authority fenced."""
        ...


@dataclass(frozen=True)
class RetainedFormat:
    """All fingerprints supplied explicitly from retained trusted artifacts."""

    format_id: str
    operational_schema_hash: str
    catalog_schema_hash: str
    reader_hash: str
    canonicalizer_hash: str

    def encoded(self) -> bytes:
        import re

        require(self.format_id == FORMAT, "schema-incompatible")
        require(all(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
                    for key, value in self.__dict__.items() if key != "format_id"),
                "schema-incompatible")
        return canonical_bytes(dict(self.__dict__))
