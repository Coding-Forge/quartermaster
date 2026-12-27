"""Default-off, injected SQL implementation for the source-catalog import.

No driver, profile discovery, credential chain, file access, or connection is
created here. Callers must inject a transaction factory, an exact target pin,
the independent AF2 authority provider, and (for DDL) a durable operator
capability. SQL identifiers are fixed in this module; every value is bound.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
import hashlib
import re
from typing import Any, Protocol
from uuid import UUID, NAMESPACE_URL, uuid5

try:
    from adapters.sql_profile import SqlSession
    from source_catalog import canonical_json_bytes
    from source_catalog_importer import (
        AuthorityQualification,
        CatalogImportAuthority,
        ExactTargetBinding,
        ImportMigrationAssessment,
        ImportQualification,
        ImporterError,
        TargetImportRepository,
        TargetImportTransaction,
        _strict_json_object,
        check_import_migration_artifact,
        validate_catalog_import_document,
    )
except ModuleNotFoundError as exc:
    if exc.name not in {"adapters", "source_catalog", "source_catalog_importer"}:
        raise
    from .adapters.sql_profile import SqlSession
    from .source_catalog import canonical_json_bytes
    from .source_catalog_importer import (
        AuthorityQualification,
        CatalogImportAuthority,
        ExactTargetBinding,
        ImportMigrationAssessment,
        ImportQualification,
        ImporterError,
        TargetImportRepository,
        TargetImportTransaction,
        _strict_json_object,
        check_import_migration_artifact,
        validate_catalog_import_document,
    )


_SQL_TIMEOUT_SECONDS = 15
_MAX_ROWS = 100_000
_MAX_VALUE_BYTES = 1_048_576
_SCHEMA_VERSION = "i2-direct-dependency-1"
_MIGRATION_VERSION = "i2-direct-dependency-1+source-catalog-import-2"
_MIGRATION_ID = "source-catalog-import-2.0.0"
_MIGRATION_HASH = "e7b9f4a43cdeb1be4a7d03b40bc04b1c21416ed6dc53df6ed936470e899c5cfb"
_FIXTURE_COLLABORATOR_MARKER = "quartermaster-synthetic-sql-fixture-v1"


def _require_fixture_collaborator(connection_factory: TargetTransactionFactory) -> None:
    if getattr(connection_factory, "_quartermaster_fixture_collaborator", None) != (
        _FIXTURE_COLLABORATOR_MARKER
    ):
        raise ImporterError("TARGET_FIXTURE_COLLABORATOR_REQUIRED")


class TargetTransactionFactory(Protocol):
    """Inject a SERIALIZABLE, non-autocommit SQL Server transaction."""

    def begin(
        self, *, target: "SqlTargetIdentity", isolation: str, timeout_seconds: int,
    ) -> SqlSession: ...


@dataclass(frozen=True, repr=False)
class SqlTargetIdentity:
    """Operator-pinned target mapping; it is not inferred from the request."""

    server_name: str
    database_name: str
    target_ref: str
    catalog_uid: str
    catalog_version_uid: str
    actor_ref: str
    namespace_uid: str

    def __repr__(self) -> str:
        return "SqlTargetIdentity(<protected>)"

    def validate(self) -> None:
        if (type(self.server_name) is not str or not self.server_name
                or len(self.server_name) > 256 or any(ord(char) < 33 for char in self.server_name)
                or type(self.database_name) is not str
                or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.database_name, re.ASCII) is None):
            raise ImporterError("TARGET_PROFILE_INVALID")
        for value in (self.target_ref, self.catalog_uid, self.catalog_version_uid):
            if type(value) is not str or not _is_uuid(value):
                raise ImporterError("TARGET_PROFILE_INVALID")
        if (type(self.actor_ref) is not str or not self.actor_ref
                or len(self.actor_ref) > 128
                or any(ord(char) < 32 for char in self.actor_ref)
                or type(self.namespace_uid) is not str or not _is_uuid(self.namespace_uid)):
            raise ImporterError("TARGET_PROFILE_INVALID")


@dataclass(frozen=True, repr=False)
class SqlTargetImportRepository(TargetImportRepository):
    """Concrete connection-injected repository; never opens a default client.

    Qualification is supplied by the caller and is rechecked without opening
    the target. The AF2 authority provider is checked before every connection
    acquisition, including when this repository is used outside the coordinator.
    """

    target: SqlTargetIdentity
    connection_factory: TargetTransactionFactory
    qualification: ImportQualification
    authority: CatalogImportAuthority
    fixture_only: bool = False

    def __post_init__(self) -> None:
        self.target.validate()
        if (self.connection_factory is None
                or type(self.qualification) is not ImportQualification
                or self.authority is None):
            raise ImporterError("TARGET_QUALIFICATION_UNAVAILABLE")
        self.qualification.validate()
        if type(self.fixture_only) is not bool:
            raise ImporterError("TARGET_FIXTURE_MODE_INVALID")
        if self.fixture_only:
            _require_fixture_collaborator(self.connection_factory)

    def _authority_open(self) -> None:
        try:
            qualification = self.authority.verify_qualification()
            if type(qualification) is not AuthorityQualification:
                raise ImporterError("AUTHORITY_ONTOLOGY_ACTIONS_CLOSED")
            qualification.validate()
        except ImporterError:
            raise
        except Exception:
            raise ImporterError("AUTHORITY_PROVIDER_UNAVAILABLE") from None

    def verify_qualification(self, binding: ExactTargetBinding) -> ImportQualification:
        binding.validate()
        self._authority_open()
        _match_profile(self.target, binding)
        return self.qualification

    def transaction(self) -> AbstractContextManager[TargetImportTransaction]:
        self._authority_open()
        return _SqlTargetImportTransaction(self)

    def fence_unknown(
        self, *, binding: ExactTargetBinding, request_id: str,
        request_hash: str, reason_code: str,
    ) -> None:
        """Persist an unresolved-operation fence without retrying its import."""
        binding.validate()
        _match_profile(self.target, binding)
        if (type(request_id) is not str or not _is_uuid(request_id)
                or type(request_hash) is not str
                or re.fullmatch(r"[0-9a-f]{64}", request_hash) is None
                or type(reason_code) is not str
                or re.fullmatch(r"[A-Z0-9_]{1,64}", reason_code) is None):
            raise ImporterError("IMPORT_FENCE_INPUT_INVALID")
        self._authority_open()
        session: SqlSession | None = None
        try:
            session = self.connection_factory.begin(
                target=self.target, isolation="SERIALIZABLE",
                timeout_seconds=_SQL_TIMEOUT_SECONDS,
            )
            identity = session.fetch(
                "SELECT DB_NAME(),CONVERT(nvarchar(256),SERVERPROPERTY('ServerName'))",
                (), max_rows=1,
            )
            if identity != ((self.target.database_name, self.target.server_name),):
                raise ImporterError("TARGET_BINDING_MISMATCH")
            existing = session.fetch(
                "SELECT request_hash FROM ontology_catalog_import.UnknownImportFence "
                "WITH (UPDLOCK,HOLDLOCK) WHERE request_id=?",
                (_sql_uuid(request_id),), max_rows=2,
            )
            if type(existing) is not tuple or len(existing) > 1:
                raise ImporterError("IMPORT_FENCE_WRITE_FAILED")
            if existing:
                if existing[0] != (request_hash,):
                    raise ImporterError("IMPORT_FENCE_CONFLICT")
            else:
                timestamp = session.fetch(
                    "SELECT CONVERT(varchar(27),SYSUTCDATETIME(),126)+'Z'", (),
                    max_rows=1,
                )
                if (type(timestamp) is not tuple or len(timestamp) != 1
                        or len(timestamp[0]) != 1 or type(timestamp[0][0]) is not str):
                    raise ImporterError("IMPORT_FENCE_WRITE_FAILED")
                affected = session.execute(
                    "INSERT INTO ontology_catalog_import.UnknownImportFence "
                    "(request_id,target_ref,catalog_uid,catalog_version_uid,store_generation,"
                    "request_hash,reason_code,recorded_at,fence_state) "
                    "VALUES (?,?,?,?,?,?,?,?, 'unknown')",
                    (
                        _sql_uuid(request_id), _sql_uuid(binding.target_ref),
                        _sql_uuid(binding.catalog_uid), _sql_uuid(binding.catalog_version_uid),
                        _sql_uuid(binding.store_generation), request_hash, reason_code,
                        timestamp[0][0],
                    ),
                )
                if type(affected) is not int or affected != 1:
                    raise ImporterError("IMPORT_FENCE_WRITE_FAILED")
            if session.commit() is not True:
                raise ImporterError("IMPORT_FENCE_WRITE_FAILED")
        except ImporterError:
            if session is not None:
                try:
                    session.rollback()
                except Exception:
                    pass
            raise
        except Exception:
            if session is not None:
                try:
                    session.rollback()
                except Exception:
                    pass
            raise ImporterError("IMPORT_FENCE_WRITE_FAILED") from None
        finally:
            if session is not None:
                try:
                    session.close()
                except Exception:
                    raise ImporterError("IMPORT_FENCE_WRITE_FAILED") from None


class _SqlTargetImportTransaction(TargetImportTransaction):
    def __init__(self, repository: SqlTargetImportRepository):
        self.repository = repository
        self.session: SqlSession | None = None
        self._rollback_confirmed = False
        self.committed = False
        self.commit_attempted = False
        self.closed = False
        self.binding: ExactTargetBinding | None = None
        self._preflight_complete = False
        self._baseline_complete = False
        self._receipt_hash_matches = False
        self._observed_inventory: tuple[tuple[str, str], ...] | None = None
        self._current_head: tuple[int, str, bytes, int, bytes, str, str] | None = None
        self._request: tuple[str, str, bytes] | None = None

    @property
    def rollback_confirmed(self) -> bool:
        return self._rollback_confirmed

    def __enter__(self) -> "_SqlTargetImportTransaction":
        if self.session is not None or self.closed:
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        self.repository._authority_open()
        try:
            self.session = self.repository.connection_factory.begin(
                target=self.repository.target,
                isolation="SERIALIZABLE",
                timeout_seconds=_SQL_TIMEOUT_SECONDS,
            )
        except Exception:
            raise ImporterError("TARGET_CONNECT_FAILED") from None
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        failure: ImporterError | None = None
        try:
            if exc_type is None:
                self.commit_attempted = True
                try:
                    if self._session().commit() is not True:
                        raise RuntimeError
                    self.committed = True
                except Exception:
                    failure = ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN")
            else:
                try:
                    self._session().rollback()
                    self._rollback_confirmed = True
                except Exception:
                    failure = ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN")
        finally:
            try:
                self._session().close()
            except Exception:
                if not self.committed:
                    self._rollback_confirmed = False
                    failure = ImporterError("IMPORT_COMMIT_OUTCOME_UNKNOWN")
            self.closed = True
        if failure is not None:
            raise failure from None
        return False

    def _session(self) -> SqlSession:
        if self.session is None or self.closed:
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        return self.session

    def _fetch(self, sql: str, values: tuple[Any, ...] = (), *, limit: int = 1) -> tuple:
        if type(values) is not tuple or type(limit) is not int or not 1 <= limit <= _MAX_ROWS:
            raise ImporterError("TARGET_QUERY_INVALID")
        try:
            rows = self._session().fetch(sql, values, max_rows=limit)
        except Exception:
            raise ImporterError("TARGET_QUERY_FAILED") from None
        if (type(rows) is not tuple or len(rows) > limit
                or any(type(row) is not tuple for row in rows)):
            raise ImporterError("TARGET_QUERY_RESULT_INVALID")
        for row in rows:
            for value in row:
                if value is not None and type(value) not in {
                    str, bytes, int, bool, UUID, Decimal, date, datetime, time,
                }:
                    raise ImporterError("TARGET_QUERY_RESULT_INVALID")
                if type(value) is bytes and len(value) > _MAX_VALUE_BYTES:
                    raise ImporterError("TARGET_QUERY_RESULT_TOO_LARGE")
                if type(value) is str and len(value.encode("utf-8")) > _MAX_VALUE_BYTES:
                    raise ImporterError("TARGET_QUERY_RESULT_TOO_LARGE")
        return rows

    def _one(self, sql: str, values: tuple[Any, ...] = ()) -> tuple | None:
        rows = self._fetch(sql, values, limit=2)
        if len(rows) > 1:
            raise ImporterError("TARGET_QUERY_RESULT_INVALID")
        return rows[0] if rows else None

    def _execute(self, sql: str, values: tuple[Any, ...]) -> None:
        try:
            affected = self._session().execute(sql, values)
        except Exception:
            raise ImporterError("TARGET_WRITE_FAILED") from None
        if type(affected) is not int or affected != 1:
            raise ImporterError("TARGET_COMPARE_AND_SWAP_FAILED")

    def verify_target_identity(self, binding: ExactTargetBinding) -> None:
        binding.validate()
        _match_profile(self.repository.target, binding)
        self.binding = binding
        row = self._one(
            "SELECT DB_NAME(),CONVERT(nvarchar(256),SERVERPROPERTY('ServerName'))"
        )
        if row != (self.repository.target.database_name, self.repository.target.server_name):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        fence = self._one(
            "SELECT request_id FROM ontology_catalog_import.UnknownImportFence "
            "WITH (UPDLOCK,HOLDLOCK) WHERE target_ref=? AND store_generation=?",
            (_sql_uuid(binding.target_ref), _sql_uuid(binding.store_generation)),
        )
        if fence is not None:
            raise ImporterError("IMPORT_OUTCOME_FENCED")
        row = self._one(
            "SELECT h.head_revision,h.document_hash,r.document_bytes,c.change_seq,"
            "r.provenance_bytes,h.provenance_hash,h.last_audit_hash,r.change_uid,"
            "c.outcome,r.target_ref,r.catalog_uid,r.store_generation,"
            "r.document_hash,r.provenance_hash,h.last_change_uid,c.audit_hash,"
            "h.store_generation,c.target_ref,c.catalog_uid,c.catalog_version_uid,"
            "c.store_generation "
            "FROM ontology_catalog_import.MetadataCatalogHead AS h "
            "WITH (UPDLOCK,HOLDLOCK) "
            "JOIN ontology_catalog_import.MetadataCatalogRevision AS r "
            "ON r.catalog_version_uid=h.catalog_version_uid "
            "AND r.revision=h.head_revision "
            "JOIN ontology_catalog_import.MetadataCatalogChange AS c "
            "ON c.change_uid=r.change_uid "
            "WHERE h.target_ref=? AND h.catalog_uid=? AND h.catalog_version_uid=?",
            (_sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
             _sql_uuid(binding.catalog_version_uid)),
        )
        if (row is None or len(row) != 21 or type(row[0]) is not int
                or type(row[1]) is not str or type(row[2]) is not bytes
                or type(row[3]) is not int or type(row[4]) is not bytes
                or type(row[5]) is not str or type(row[6]) is not str
                or row[8] != "committed"
                or _canonical_uuid(row[7]) is None
                or _canonical_uuid(row[9]) != binding.target_ref
                or _canonical_uuid(row[10]) != binding.catalog_uid
                or _canonical_uuid(row[11]) != binding.store_generation
                or row[12] != row[1] or row[13] != row[5]
                or _canonical_uuid(row[14]) != _canonical_uuid(row[7])
                or row[15] != row[6]
                or _canonical_uuid(row[16]) != binding.store_generation
                or _canonical_uuid(row[17]) != binding.target_ref
                or _canonical_uuid(row[18]) != binding.catalog_uid
                or _canonical_uuid(row[19]) != binding.catalog_version_uid
                or _canonical_uuid(row[20]) != binding.store_generation
                or hashlib.sha256(row[2]).hexdigest() != row[1]
                or hashlib.sha256(row[4]).hexdigest() != row[5]):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        self._current_head = (
            row[0], row[1], row[2], row[3], row[4], row[5], row[6],
        )

    def verify_invariant_preflight(self, binding: ExactTargetBinding) -> None:
        if self.binding != binding or self._current_head is None:
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        inventory = self._fetch(
            "SELECT s.name,t.name FROM sys.tables AS t "
            "JOIN sys.schemas AS s ON s.schema_id=t.schema_id "
            "WHERE t.is_ms_shipped=0 ORDER BY s.name,t.name",
            limit=_MAX_ROWS,
        )
        observed = tuple((row[0], row[1]) for row in inventory if len(row) == 2)
        if observed != _EXPECTED_INVENTORY:
            raise ImporterError("TARGET_INVENTORY_MISMATCH")
        self._observed_inventory = observed

        protected_hashes = []
        for table in _PROTECTED_TABLES:
            rows = self._fetch(
                f"SELECT * FROM [dbo].[{table}]",
                limit=_EXPECTED_PROTECTED_COUNTS[table] + 1,
            )
            if len(rows) != _EXPECTED_PROTECTED_COUNTS[table]:
                raise ImporterError("PROTECTED_TABLE_SNAPSHOT_MISMATCH")
            row_payload = sorted(_row_bytes(row) for row in rows)
            table_hash = hashlib.sha256(
                canonical_json_bytes({"table": table, "rows": [item.hex() for item in row_payload]})
            ).hexdigest()
            protected_hashes.append((table, table_hash))
        if tuple(protected_hashes) != binding.protected_source_catalog_hashes:
            raise ImporterError("PROTECTED_TABLE_SNAPSHOT_MISMATCH")

        self._preflight_complete = True

    def verify_mutable_baseline(self, binding: ExactTargetBinding) -> None:
        if (not self._preflight_complete or self.binding != binding
                or self._baseline_complete or self._observed_inventory is None):
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        counts: list[tuple[str, str, int]] = []
        for schema, table in _COUNT_TABLES:
            # Identifiers here are literal module-owned allowlist values.
            row = self._one(f"SELECT COUNT_BIG(*) FROM [{schema}].[{table}]")
            if row is None or len(row) != 1 or type(row[0]) is not int or row[0] < 0:
                raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
            counts.append((schema, table, row[0]))
        legacy_counts = tuple(
            (table, count) for schema, table, count in counts if schema == "dbo"
        )
        if legacy_counts != _EXPECTED_COUNTS:
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
        inventory_hash = hashlib.sha256(canonical_json_bytes({
            "inventory": [list(item) for item in self._observed_inventory],
            "counts": [list(item) for item in counts],
        })).hexdigest()
        if inventory_hash != binding.preflight_inventory_hash:
            raise ImporterError("TARGET_INVENTORY_MISMATCH")
        self._baseline_complete = True

    def lookup_receipt(self, request_id: str, request_hash: str) -> bytes | None:
        if not self._preflight_complete or self.binding is None:
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        self._request = (request_id, request_hash, b"")
        row = self._one(
            "SELECT request_hash,receipt_bytes FROM ontology_catalog_import.CommitReceipt "
            "WITH (UPDLOCK,HOLDLOCK) WHERE request_id=?",
            (_sql_uuid(request_id),),
        )
        if row is None:
            self._receipt_hash_matches = False
            return None
        if (len(row) != 2 or type(row[0]) is not str
                or type(row[1]) is not bytes):
            self._receipt_hash_matches = False
            return b""
        self._receipt_hash_matches = row[0] == request_hash
        return row[1]

    def verify_expected_head(self, binding: ExactTargetBinding) -> None:
        if (not self._preflight_complete or not self._baseline_complete
                or self.binding != binding or self._current_head is None):
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        current = self._one(
            "SELECT h.head_revision,h.document_hash,r.document_bytes,c.change_seq,"
            "r.provenance_bytes,h.provenance_hash,h.last_audit_hash "
            "FROM ontology_catalog_import.MetadataCatalogHead AS h "
            "WITH (UPDLOCK,HOLDLOCK) "
            "JOIN ontology_catalog_import.MetadataCatalogRevision AS r "
            "ON r.catalog_version_uid=h.catalog_version_uid AND r.revision=h.head_revision "
            "JOIN ontology_catalog_import.MetadataCatalogChange AS c ON c.change_uid=r.change_uid "
            "WHERE h.target_ref=? AND h.catalog_uid=? AND h.catalog_version_uid=? "
            "AND h.store_generation=?",
            (_sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
             _sql_uuid(binding.catalog_version_uid), _sql_uuid(binding.store_generation)),
        )
        if (current is None or len(current) != 7
                or current[:4] != self._current_head[:4]
                or current[4:] != self._current_head[4:]):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        if current[0] != binding.expected_head_revision or current[1] != binding.expected_head_hash:
            raise ImporterError("TARGET_BINDING_MISMATCH")

    def compare_and_append(
        self, *, binding: ExactTargetBinding, document: bytes,
        request_id: str, request_hash: str,
    ) -> bytes:
        if (not self._preflight_complete or not self._baseline_complete
                or self.binding != binding
                or self._current_head is None or self._request is None
                or self._request[:2] != (request_id, request_hash)):
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        if type(document) is not bytes or not document or len(document) > _MAX_VALUE_BYTES:
            raise ImporterError("IMPORT_DOCUMENT_INVALID")
        try:
            import_document = validate_catalog_import_document(
                document=document, binding=binding,
            )
            semantic_hash = import_document["semantic_manifest_sha256"]
            if (type(semantic_hash) is not str
                    or re.fullmatch(r"[0-9a-f]{64}", semantic_hash) is None):
                raise ValueError
            provenance = {
                "contract": "source-catalog-import-provenance-1.0.0",
                "source_intent_sha256": import_document["source_intent_sha256"],
                "semantic_manifest_sha256": semantic_hash,
                "lineage": import_document["lineage"],
                "provenance": import_document["provenance"],
                "objects": [
                    {
                        "object_ref": item["object_ref"],
                        "source_metadata": item["source_metadata"],
                    }
                    for item in import_document["objects"]
                ],
            }
            provenance_bytes = canonical_json_bytes(provenance)
            if not provenance_bytes or len(provenance_bytes) > _MAX_VALUE_BYTES:
                raise ValueError
            source_intent_hash = import_document["source_intent_sha256"]
            if (type(source_intent_hash) is not str
                    or re.fullmatch(r"[0-9a-f]{64}", source_intent_hash) is None):
                raise ValueError
        except Exception:
            raise ImporterError("IMPORT_DOCUMENT_INVALID") from None

        prior_revision, prior_hash, prior_bytes, prior_seq, prior_provenance, prior_provenance_hash, prior_audit_hash = self._current_head
        if prior_revision >= 9_007_199_254_740_991:
            raise ImporterError("TARGET_CHECKPOINT_EXHAUSTED")
        revision = prior_revision + 1
        change_seq = revision
        artifact_hash = hashlib.sha256(document).hexdigest()
        artifact_uid = str(uuid5(NAMESPACE_URL, f"source-catalog-import:{request_id}"))
        change_uid = str(uuid5(NAMESPACE_URL, f"source-catalog-import-change:{request_id}"))
        resulting_hash = artifact_hash
        provenance_hash = hashlib.sha256(provenance_bytes).hexdigest()
        audit_payload = {
            "domain": "source-catalog-import-audit-v1",
            "request_id": request_id,
            "request_hash": request_hash,
            "artifact_sha256": artifact_hash,
            "target_ref": binding.target_ref,
            "catalog_uid": binding.catalog_uid,
            "catalog_version_uid": binding.catalog_version_uid,
            "store_generation": binding.store_generation,
            "prior_head_revision": prior_revision,
            "resulting_head_revision": revision,
            "prior_head_hash": prior_hash,
            "resulting_head_hash": resulting_hash,
            "change_seq": change_seq,
            "prior_provenance_hash": prior_provenance_hash,
            "resulting_provenance_hash": provenance_hash,
        }
        audit_hash = hashlib.sha256(canonical_json_bytes(audit_payload)).hexdigest()
        receipt: dict[str, Any] = {
            "contract": "source-catalog-import-receipt-1.0.0",
            "request_id": request_id,
            "request_hash": request_hash,
            "artifact_sha256": artifact_hash,
            "target_ref": binding.target_ref,
            "catalog_uid": binding.catalog_uid,
            "catalog_version_uid": binding.catalog_version_uid,
            "store_generation": binding.store_generation,
            "prior_head_revision": prior_revision,
            "resulting_head_revision": revision,
            "prior_head_hash": prior_hash,
            "resulting_head_hash": resulting_hash,
            "prior_provenance_hash": prior_provenance_hash,
            "resulting_provenance_hash": provenance_hash,
            "change_seq": change_seq,
            "audit_hash": audit_hash,
        }
        receipt["result_hash"] = hashlib.sha256(
            b"source-catalog-import-result-v1" + canonical_json_bytes(receipt)
        ).hexdigest()
        receipt_bytes = canonical_json_bytes(receipt)
        receipt_hash = hashlib.sha256(receipt_bytes).hexdigest()
        result_payload = {
            "domain": "source-catalog-import-change-v1",
            "receipt": receipt,
            "prior_revision_bytes_sha256": hashlib.sha256(prior_bytes).hexdigest(),
            "prior_provenance_bytes_sha256": hashlib.sha256(prior_provenance).hexdigest(),
            "prior_audit_hash": prior_audit_hash,
            "change_uid": change_uid,
            "source_intent_sha256": source_intent_hash,
        }
        recorded_at = self._one(
            "SELECT CONVERT(varchar(27),SYSUTCDATETIME(),126)+'Z'"
        )
        if recorded_at is None or len(recorded_at) != 1 or type(recorded_at[0]) is not str:
            raise ImporterError("TARGET_AUDIT_UNAVAILABLE")
        result_payload["actor_ref"] = self.repository.target.actor_ref
        result_payload["recorded_at"] = recorded_at[0]
        change_hash = hashlib.sha256(canonical_json_bytes(result_payload)).hexdigest()

        self._execute(
            "INSERT INTO ontology_catalog_import.MetadataCatalogChange "
            "(change_uid,target_ref,catalog_uid,catalog_version_uid,store_generation,"
            "request_id,request_hash,prior_revision,resulting_revision,actor_ref,"
            "change_seq,operation_hash,change_hash,previous_audit_hash,audit_hash,recorded_at,"
            "outcome,receipt_hash,receipt_bytes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'committed',?,?)",
            (
                change_uid, _sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
                _sql_uuid(binding.catalog_version_uid), _sql_uuid(binding.store_generation),
                _sql_uuid(request_id), request_hash, prior_revision, revision,
                self.repository.target.actor_ref, change_seq, request_hash, change_hash,
                prior_audit_hash, audit_hash, recorded_at[0], receipt_hash, receipt_bytes,
            ),
        )
        self._execute(
            "INSERT INTO ontology_catalog_import.MetadataCatalogRevision "
            "(catalog_version_uid,revision,target_ref,catalog_uid,store_generation,"
            "document_bytes,document_hash,provenance_bytes,provenance_hash,change_uid) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                _sql_uuid(binding.catalog_version_uid), revision,
                _sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
                _sql_uuid(binding.store_generation), document, resulting_hash,
                provenance_bytes, provenance_hash, change_uid,
            ),
        )
        self._execute(
            "INSERT INTO ontology_catalog_import.ArtifactRevision "
            "(artifact_uid,target_ref,catalog_uid,catalog_version_uid,catalog_revision,"
            "store_generation,request_id,request_hash,artifact_hash,semantic_manifest_hash,"
            "provenance_hash,artifact_bytes,provenance_bytes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                artifact_uid, _sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
                _sql_uuid(binding.catalog_version_uid), revision,
                _sql_uuid(binding.store_generation), _sql_uuid(request_id), request_hash,
                artifact_hash, semantic_hash, provenance_hash, document, provenance_bytes,
            ),
        )
        self._execute(
            "INSERT INTO ontology_catalog_import.CommitReceipt "
            "(request_id,target_ref,catalog_uid,catalog_version_uid,store_generation,"
            "request_hash,result_hash,artifact_uid,change_uid,prior_revision,"
            "resulting_revision,prior_head_hash,resulting_head_hash,change_seq,audit_hash,"
            "receipt_bytes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                _sql_uuid(request_id), _sql_uuid(binding.target_ref),
                _sql_uuid(binding.catalog_uid), _sql_uuid(binding.catalog_version_uid),
                _sql_uuid(binding.store_generation), request_hash, receipt["result_hash"],
                artifact_uid, change_uid, prior_revision, revision,
                prior_hash, resulting_hash, change_seq, audit_hash, receipt_bytes,
            ),
        )
        self._execute(
            "UPDATE ontology_catalog_import.MetadataCatalogHead "
            "SET store_generation=?,head_revision=?,document_hash=?,provenance_hash=?,"
            "last_change_uid=?,last_audit_hash=? "
            "WHERE target_ref=? AND catalog_uid=? AND catalog_version_uid=? "
            "AND store_generation=? AND head_revision=? AND document_hash=? "
            "AND provenance_hash=? AND last_audit_hash=?",
            (
                _sql_uuid(binding.store_generation), revision, resulting_hash,
                provenance_hash, change_uid, audit_hash, _sql_uuid(binding.target_ref),
                _sql_uuid(binding.catalog_uid), _sql_uuid(binding.catalog_version_uid),
                _sql_uuid(binding.store_generation), prior_revision, prior_hash,
                prior_provenance_hash, prior_audit_hash,
            ),
        )
        self._request = (request_id, request_hash, document)
        self._receipt_hash_matches = True
        return receipt_bytes

    def readback_exact(
        self, *, binding: ExactTargetBinding, request_id: str, request_hash: str,
    ) -> bytes:
        if not self._preflight_complete or self.binding != binding:
            raise ImporterError("IMPORT_TRANSACTION_STATE_INVALID")
        row = self._one(
            "SELECT request_hash,receipt_bytes,result_hash,artifact_uid,change_uid,"
            "target_ref,catalog_uid,catalog_version_uid,store_generation,"
            "prior_revision,resulting_revision,prior_head_hash,resulting_head_hash,"
            "change_seq,audit_hash "
            "FROM ontology_catalog_import.CommitReceipt "
            "WHERE request_id=?",
            (_sql_uuid(request_id),),
        )
        if (row is None or len(row) != 15 or row[0] != request_hash
                or not self._receipt_hash_matches
                or type(row[1]) is not bytes or type(row[2]) is not str):
            raise ImporterError("IMPORT_READBACK_MISMATCH")
        try:
            receipt = _strict_json_object(row[1], "IMPORT_RECEIPT_INVALID")
            artifact_hash = receipt["artifact_sha256"]
            revision = receipt["resulting_head_revision"]
            change_seq = receipt["change_seq"]
            change_uid = str(_canonical_uuid(row[4]))
            artifact_uid = str(_canonical_uuid(row[3]))
        except Exception:
            raise ImporterError("IMPORT_READBACK_MISMATCH") from None
        artifact = self._one(
            "SELECT target_ref,catalog_uid,catalog_version_uid,catalog_revision,"
            "store_generation,request_hash,artifact_hash,semantic_manifest_hash,"
            "provenance_hash,artifact_bytes,provenance_bytes "
            "FROM ontology_catalog_import.ArtifactRevision WHERE request_id=?",
            (_sql_uuid(request_id),),
        )
        change = self._one(
            "SELECT change_uid,target_ref,catalog_uid,catalog_version_uid,store_generation,"
            "request_hash,prior_revision,resulting_revision,change_seq,operation_hash,"
            "change_hash,previous_audit_hash,audit_hash,receipt_hash,receipt_bytes,outcome,"
            "actor_ref,recorded_at "
            "FROM ontology_catalog_import.MetadataCatalogChange WHERE request_id=?",
            (_sql_uuid(request_id),),
        )
        revision_row = self._one(
            "SELECT target_ref,catalog_uid,store_generation,document_bytes,document_hash,"
            "provenance_bytes,provenance_hash,change_uid "
            "FROM ontology_catalog_import.MetadataCatalogRevision "
            "WHERE catalog_version_uid=? AND revision=?",
            (_sql_uuid(binding.catalog_version_uid), revision),
        )
        current_head = self._one(
            "SELECT head_revision,document_hash,provenance_hash,last_change_uid,"
            "last_audit_hash,store_generation "
            "FROM ontology_catalog_import.MetadataCatalogHead "
            "WHERE target_ref=? AND catalog_uid=? AND catalog_version_uid=?",
            (_sql_uuid(binding.target_ref), _sql_uuid(binding.catalog_uid),
             _sql_uuid(binding.catalog_version_uid)),
        )
        if (artifact is None or len(artifact) != 11
                or _canonical_uuid(artifact[0]) != binding.target_ref
                or _canonical_uuid(artifact[1]) != _sql_uuid(binding.catalog_uid)
                or _canonical_uuid(artifact[2]) != _sql_uuid(binding.catalog_version_uid)
                or artifact[3] != revision
                or _canonical_uuid(artifact[4]) != binding.store_generation
                or artifact[5] != request_hash or artifact[6] != artifact_hash
                or type(artifact[9]) is not bytes or type(artifact[10]) is not bytes
                or hashlib.sha256(artifact[9]).hexdigest() != artifact_hash
                or hashlib.sha256(artifact[10]).hexdigest() != artifact[8]
                or change is None or len(change) != 18
                or _canonical_uuid(change[0]) != change_uid
                or _canonical_uuid(change[1]) != binding.target_ref
                or _canonical_uuid(change[2]) != binding.catalog_uid
                or _canonical_uuid(change[3]) != binding.catalog_version_uid
                or _canonical_uuid(change[4]) != binding.store_generation
                or change[5] != request_hash or change[6] != receipt.get("prior_head_revision")
                or change[7] != revision or change[8] != change_seq
                or change[12] != receipt.get("audit_hash")
                or change[13] != hashlib.sha256(row[1]).hexdigest()
                or change[14] != row[1] or change[15] != "committed"
                or change[16] != self.repository.target.actor_ref
                or type(change[17]) is not str
                or revision_row is None or len(revision_row) != 8
                or _canonical_uuid(revision_row[0]) != binding.target_ref
                or _canonical_uuid(revision_row[1]) != binding.catalog_uid
                or _canonical_uuid(revision_row[2]) != binding.store_generation
                or type(revision_row[3]) is not bytes
                or type(revision_row[5]) is not bytes
                or revision_row[4] != artifact_hash
                or revision_row[6] != artifact[8]
                or _canonical_uuid(revision_row[7]) != change_uid
                or revision_row[3] != artifact[9]
                or revision_row[5] != artifact[10]
                or current_head is None or len(current_head) != 6
                or type(current_head[0]) is not int or current_head[0] < revision
                or _canonical_uuid(current_head[5]) != binding.store_generation
                or (current_head[0] == revision and (
                    current_head[1] != receipt.get("resulting_head_hash")
                    or current_head[2] != receipt.get("resulting_provenance_hash")
                    or _canonical_uuid(current_head[3]) != change_uid
                    or current_head[4] != receipt.get("audit_hash")
                ))
                or row[2] != receipt.get("result_hash")
                or row[3] != artifact_uid
                or row[4] != change_uid
                or _canonical_uuid(row[5]) != binding.target_ref
                or _canonical_uuid(row[6]) != binding.catalog_uid
                or _canonical_uuid(row[7]) != binding.catalog_version_uid
                or _canonical_uuid(row[8]) != binding.store_generation
                or row[9] != receipt.get("prior_head_revision")
                or row[10] != revision
                or row[11] != receipt.get("prior_head_hash")
                or row[12] != receipt.get("resulting_head_hash")
                or row[13] != change_seq or row[14] != receipt.get("audit_hash")):
            raise ImporterError("IMPORT_READBACK_MISMATCH")
        try:
            artifact_document = _strict_json_object(artifact[9], "IMPORT_DOCUMENT_INVALID")
            provenance = _strict_json_object(artifact[10], "IMPORT_DOCUMENT_INVALID")
            prior_revision_row = self._one(
                "SELECT document_bytes,document_hash,provenance_bytes,provenance_hash "
                "FROM ontology_catalog_import.MetadataCatalogRevision "
                "WHERE catalog_version_uid=? AND revision=?",
                (_sql_uuid(binding.catalog_version_uid), receipt["prior_head_revision"]),
            )
        except Exception:
            raise ImporterError("IMPORT_READBACK_MISMATCH") from None
        if (prior_revision_row is None or len(prior_revision_row) != 4
                or type(prior_revision_row[0]) is not bytes
                or type(prior_revision_row[2]) is not bytes
                or hashlib.sha256(prior_revision_row[0]).hexdigest() != row[11]
                or hashlib.sha256(prior_revision_row[2]).hexdigest()
                    != receipt.get("prior_provenance_hash")
                or prior_revision_row[1] != row[11]
                or prior_revision_row[3] != receipt.get("prior_provenance_hash")
                or artifact_document.get("semantic_manifest_sha256") != artifact[7]
                or provenance.get("semantic_manifest_sha256") != artifact[7]
                or change[9] != request_hash
                or change[10] != hashlib.sha256(canonical_json_bytes({
                    "domain": "source-catalog-import-change-v1",
                    "receipt": receipt,
                    "prior_revision_bytes_sha256": hashlib.sha256(prior_revision_row[0]).hexdigest(),
                    "prior_provenance_bytes_sha256": hashlib.sha256(prior_revision_row[2]).hexdigest(),
                    "prior_audit_hash": change[11],
                    "change_uid": change_uid,
                    "source_intent_sha256": artifact_document.get("source_intent_sha256"),
                    "actor_ref": change[16],
                    "recorded_at": change[17],
                })).hexdigest()
                or (self._request is not None and self._request[2]
                    and artifact[9] != self._request[2])):
            raise ImporterError("IMPORT_READBACK_MISMATCH")
        if (type(receipt.get("prior_provenance_hash")) is not str
                or type(receipt.get("resulting_provenance_hash")) is not str
                or receipt["resulting_provenance_hash"] != artifact[8]
                or hashlib.sha256(revision_row[5]).hexdigest() != receipt["resulting_provenance_hash"]
                or artifact_uid != str(uuid5(NAMESPACE_URL, f"source-catalog-import:{request_id}"))
                or change_uid != str(uuid5(NAMESPACE_URL, f"source-catalog-import-change:{request_id}"))):
            raise ImporterError("IMPORT_READBACK_MISMATCH")
        return row[1]


class MigrationOperatorCapability(Protocol):
    """Independent durable permit/fence for one explicit operator DDL attempt.

    verify must deny previously-applied, prepared, unresolved, or UNKNOWN
    migration state. It may return true only for the one never-attempted
    migration and exact target supplied here. UNKNOWN is never recoverable by
    this runner; reconcile it outside this interface before a separately
    reviewed migration is considered.
    """

    def verify(self, *, migration_id: str, target: SqlTargetIdentity) -> bool: ...
    def prepare(self, *, migration_id: str, artifact_hash: str,
                target: SqlTargetIdentity) -> str: ...
    def complete(self, *, ticket: str, result_hash: str) -> bool: ...
    def aborted(self, *, ticket: str) -> bool: ...
    def unknown(self, *, ticket: str | None, artifact_hash: str) -> None: ...


class MigrationState:
    """Stable migration runner outcomes; UNKNOWN is durable and never retried."""

    READY = "ready"
    APPLIED = "applied"
    ABORTED = "aborted"
    UNKNOWN = "unknown"


class SqlImportMigrationRunner:
    """Concrete checksum-gated, explicitly operator-authorized additive DDL.

    Execution requires manifest permission, a durable operator capability,
    and an explicit connection factory. The current manifest does not permit
    execution. Any ambiguous DDL/commit/acknowledgement records UNKNOWN
    externally; this runner has no recovery or automatic retry operation.
    """

    def __init__(
        self, *, target: SqlTargetIdentity,
        connection_factory: TargetTransactionFactory,
        operator_capability: MigrationOperatorCapability | None = None,
        fixture_only: bool = False,
    ) -> None:
        target.validate()
        if connection_factory is None:
            raise ImporterError("MIGRATION_CONNECTION_FACTORY_REQUIRED")
        if type(fixture_only) is not bool:
            raise ImporterError("TARGET_FIXTURE_MODE_INVALID")
        if fixture_only:
            _require_fixture_collaborator(connection_factory)
        self.target = target
        self.connection_factory = connection_factory
        self.operator_capability = operator_capability
        self.state = MigrationState.READY

    def run(
        self, *, binding: ExactTargetBinding,
        sql_bytes: bytes, manifest_bytes: bytes,
        allow_operator_migration: bool = False,
    ) -> ImportMigrationAssessment:
        if allow_operator_migration is not True or self.operator_capability is None:
            raise ImporterError("IMPORT_MIGRATION_DISABLED")
        binding.validate()
        _match_profile(self.target, binding)
        assessment = check_import_migration_artifact(
            sql_bytes=sql_bytes, manifest_bytes=manifest_bytes,
        )
        if assessment.execution_permitted is not True:
            raise ImporterError("IMPORT_MIGRATION_DISABLED")
        try:
            if self.operator_capability.verify(
                migration_id=_MIGRATION_ID, target=self.target,
            ) is not True:
                raise ImporterError("MIGRATION_OPERATOR_CAPABILITY_DENIED")
        except ImporterError:
            raise
        except Exception:
            raise ImporterError("MIGRATION_OPERATOR_CAPABILITY_UNAVAILABLE") from None
        session: SqlSession | None = None
        ticket: str | None = None
        committed = False
        rollback_confirmed = False
        prepare_attempted = False
        result: ImportMigrationAssessment | None = None
        try:
            session = self.connection_factory.begin(
                target=self.target, isolation="SERIALIZABLE",
                timeout_seconds=_SQL_TIMEOUT_SECONDS,
            )
            self._verify_pre_migration(session, binding)
            prepare_attempted = True
            ticket = self.operator_capability.prepare(
                migration_id=_MIGRATION_ID,
                artifact_hash=assessment.artifact_sha256,
                target=self.target,
            )
            if type(ticket) is not str or not ticket or len(ticket) > 256:
                self.state = MigrationState.UNKNOWN
                self._fence_unknown(None, assessment.artifact_sha256)
                raise ImporterError("MIGRATION_OPERATOR_CAPABILITY_UNAVAILABLE")
            for batch in _migration_batches(sql_bytes):
                affected = session.execute(batch.decode("utf-8"), ())
                if type(affected) is not int:
                    raise ImporterError("MIGRATION_DDL_RESULT_INVALID")
            self._verify_post_migration(session)
            if session.commit() is not True:
                raise RuntimeError
            committed = True
            result_hash = hashlib.sha256(
                (assessment.artifact_sha256 + assessment.manifest_sha256).encode("ascii")
            ).hexdigest()
            if self.operator_capability.complete(ticket=ticket, result_hash=result_hash) is not True:
                self.state = MigrationState.UNKNOWN
                self.operator_capability.unknown(
                    ticket=ticket, artifact_hash=assessment.artifact_sha256,
                )
                raise ImporterError("MIGRATION_OUTCOME_UNKNOWN")
            self.state = MigrationState.APPLIED
            result = assessment
        except ImporterError:
            if committed:
                self.state = MigrationState.UNKNOWN
                self._fence_unknown(ticket, assessment.artifact_sha256)
                raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
            rollback_confirmed = self._rollback(session)
            if prepare_attempted and ticket is None:
                self.state = MigrationState.UNKNOWN
                self._fence_unknown(None, assessment.artifact_sha256)
                raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
            if ticket is not None:
                if rollback_confirmed:
                    try:
                        if self.operator_capability.aborted(ticket=ticket) is True:
                            self.state = MigrationState.ABORTED
                            raise
                    except ImporterError:
                        raise
                    except Exception:
                        pass
                self.state = MigrationState.UNKNOWN
                self._fence_unknown(ticket, assessment.artifact_sha256)
                raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
            raise
        except Exception:
            if committed:
                self.state = MigrationState.UNKNOWN
                self._fence_unknown(ticket, assessment.artifact_sha256)
                raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
            rollback_confirmed = self._rollback(session)
            if ticket is not None and rollback_confirmed:
                try:
                    if self.operator_capability.aborted(ticket=ticket) is True:
                        self.state = MigrationState.ABORTED
                        raise ImporterError("MIGRATION_DDL_FAILED") from None
                except ImporterError:
                    raise
                except Exception:
                    pass
            self.state = MigrationState.UNKNOWN
            self._fence_unknown(ticket, assessment.artifact_sha256)
            raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
        finally:
            if session is not None:
                try:
                    session.close()
                except Exception:
                    self.state = MigrationState.UNKNOWN
                    self._fence_unknown(ticket, assessment.artifact_sha256)
                    raise ImporterError("MIGRATION_OUTCOME_UNKNOWN") from None
        if result is None or self.state is not MigrationState.APPLIED:
            raise ImporterError("MIGRATION_OUTCOME_UNKNOWN")
        return result

    def _rollback(self, session: SqlSession | None) -> bool:
        if session is None:
            return False
        try:
            session.rollback()
            return True
        except Exception:
            return False

    def _fence_unknown(self, ticket: str | None, artifact_hash: str) -> None:
        if self.operator_capability is None:
            return
        try:
            self.operator_capability.unknown(ticket=ticket, artifact_hash=artifact_hash)
        except Exception:
            pass

    def _read(self, session: SqlSession, sql: str, values: tuple = (), limit: int = 1) -> tuple:
        try:
            rows = session.fetch(sql, values, max_rows=limit)
        except Exception:
            raise ImporterError("MIGRATION_PREFLIGHT_FAILED") from None
        if (type(rows) is not tuple or len(rows) > limit
                or any(type(row) is not tuple for row in rows)):
            raise ImporterError("MIGRATION_PREFLIGHT_FAILED")
        return rows

    def _verify_pre_migration(self, session: SqlSession, binding: ExactTargetBinding) -> None:
        identity = self._read(
            session, "SELECT DB_NAME(),CONVERT(nvarchar(256),SERVERPROPERTY('ServerName'))",
        )
        if identity != ((self.target.database_name, self.target.server_name),):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        state = self._read(
            session,
            "SELECT store_generation,physical_schema_version,restore_mode "
            "FROM ontology_i2.StoreState WITH (UPDLOCK,HOLDLOCK) WHERE singleton=1",
        )
        if (len(state) != 1 or len(state[0]) != 3
                or _canonical_uuid(state[0][0]) != binding.store_generation
                or state[0][1] != _SCHEMA_VERSION or state[0][2] not in (False, 0)):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        head = self._read(
            session,
            "SELECT v.head_revision,r.document_hash FROM ontology_i2.CatalogVersion AS v "
            "WITH (UPDLOCK,HOLDLOCK) JOIN ontology_i2.CatalogRevision AS r "
            "ON r.version_uid=v.version_uid AND r.revision=v.head_revision "
            "WHERE v.version_uid=?",
            (_sql_uuid(binding.catalog_version_uid),),
        )
        if head != ((binding.expected_head_revision, binding.expected_head_hash),):
            raise ImporterError("TARGET_BINDING_MISMATCH")
        names = self._read(
            session,
            "SELECT s.name,t.name FROM sys.tables AS t JOIN sys.schemas AS s "
            "ON s.schema_id=t.schema_id WHERE t.is_ms_shipped=0 ORDER BY s.name,t.name",
            limit=_MAX_ROWS,
        )
        actual = tuple((row[0], row[1]) for row in names if len(row) == 2)
        if actual != _EXPECTED_PRE_MIGRATION_INVENTORY:
            raise ImporterError("TARGET_INVENTORY_MISMATCH")
        actual_counts = _verify_counts(
            session, self._read, tables=_PRE_MIGRATION_COUNT_TABLES,
        )
        legacy_counts = tuple(
            (table, count) for schema, table, count in actual_counts if schema == "dbo"
        )
        if legacy_counts != _EXPECTED_COUNTS:
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
        for table in _PROTECTED_TABLES:
            rows = self._read(session, f"SELECT * FROM [dbo].[{table}]", limit=2)
            if len(rows) != _EXPECTED_PROTECTED_COUNTS[table]:
                raise ImporterError("PROTECTED_TABLE_SNAPSHOT_MISMATCH")
            actual_hash = hashlib.sha256(canonical_json_bytes({
                "table": table, "rows": [_row_bytes(row).hex() for row in sorted(rows, key=_row_bytes)],
            })).hexdigest()
            expected_hash = dict(binding.protected_source_catalog_hashes)[table]
            if actual_hash != expected_hash:
                raise ImporterError("PROTECTED_TABLE_SNAPSHOT_MISMATCH")

    def _verify_post_migration(self, session: SqlSession) -> None:
        names = self._read(
            session,
            "SELECT s.name,t.name FROM sys.tables AS t JOIN sys.schemas AS s "
            "ON s.schema_id=t.schema_id WHERE t.is_ms_shipped=0 ORDER BY s.name,t.name",
            limit=_MAX_ROWS,
        )
        actual = tuple((row[0], row[1]) for row in names if len(row) == 2)
        if actual != _EXPECTED_INVENTORY:
            raise ImporterError("MIGRATION_POSTCONDITION_FAILED")
        schema = self._read(
            session,
            "SELECT s.name FROM sys.schemas AS s WHERE s.name=N'ontology_catalog_import'",
        )
        if schema != (("ontology_catalog_import",),):
            raise ImporterError("MIGRATION_POSTCONDITION_FAILED")
        for name in _IMPORT_TABLES:
            table = self._read(
                session,
                "SELECT t.name FROM sys.tables AS t JOIN sys.schemas AS s "
                "ON s.schema_id=t.schema_id WHERE s.name=N'ontology_catalog_import' AND t.name=?",
                (name,),
            )
            if table != ((name,),):
                raise ImporterError("MIGRATION_POSTCONDITION_FAILED")


def _verify_counts(
    session: SqlSession, read: Any, *,
    tables: tuple[tuple[str, str], ...] | None = None,
) -> tuple[tuple[str, str, int], ...]:
    if tables is None:
        tables = _COUNT_TABLES
    result = []
    for schema, table in tables:
        rowset = read(session, f"SELECT COUNT_BIG(*) FROM [{schema}].[{table}]", limit=1)
        if (len(rowset) != 1 or len(rowset[0]) != 1
                or type(rowset[0][0]) is not int or rowset[0][0] < 0):
            raise ImporterError("TARGET_PREFLIGHT_COUNTS_UNVERIFIED")
        result.append((schema, table, rowset[0][0]))
    return tuple(result)


def _migration_batches(sql_bytes: bytes) -> tuple[bytes, ...]:
    # Independently pin the exact reviewed bytes here as well as at the
    # checksum/manifest gate: batch shape alone cannot validate SQL statements.
    if type(sql_bytes) is not bytes or hashlib.sha256(sql_bytes).hexdigest() != _MIGRATION_HASH:
        raise ImporterError("IMPORT_MIGRATION_ARTIFACT_INVALID")
    batches = re.split(rb"(?m)^[ \t]*GO[ \t]*\r?$", sql_bytes)
    # The reviewed artifact ends with GO, leaving a whitespace-only split tail.
    if (len(batches) != 3 or any(not item.strip() for item in batches[:2])
            or batches[2].strip()):
        raise ImporterError("IMPORT_MIGRATION_ARTIFACT_INVALID")
    approved_batches = tuple(item.strip() for item in batches[:2])
    if any(re.search(rb"(?im)^\s*(DROP|ALTER)\s+", item) for item in approved_batches):
        raise ImporterError("IMPORT_MIGRATION_ARTIFACT_INVALID")
    return approved_batches


def _match_profile(target: SqlTargetIdentity, binding: ExactTargetBinding) -> None:
    if (binding.target_ref != target.target_ref
            or binding.catalog_uid != target.catalog_uid
            or binding.catalog_version_uid != target.catalog_version_uid):
        raise ImporterError("TARGET_BINDING_MISMATCH")


def _is_uuid(value: str) -> bool:
    try:
        parsed = UUID(value)
    except (ValueError, TypeError, AttributeError):
        return False
    return str(parsed) == value


def _canonical_uuid(value: Any) -> str | None:
    if isinstance(value, UUID):
        return str(value)
    if type(value) is str and _is_uuid(value):
        return value
    return None


def _sql_uuid(value: str) -> str:
    if not _is_uuid(value):
        raise ImporterError("TARGET_BINDING_INVALID")
    return value


def _row_bytes(row: tuple[Any, ...]) -> bytes:
    encoded: list[Any] = []
    for value in row:
        if value is None or type(value) in (str, int, bool):
            encoded.append(value)
        elif type(value) is bytes:
            encoded.append({"binary_hex": value.hex()})
        elif isinstance(value, UUID):
            encoded.append({"uuid": str(value)})
        elif isinstance(value, Decimal):
            encoded.append({"decimal": format(value, "f")})
        elif isinstance(value, (datetime, date, time)):
            encoded.append({"datetime": value.isoformat()})
        else:
            raise ImporterError("PROTECTED_TABLE_SNAPSHOT_UNSUPPORTED")
    return canonical_json_bytes(encoded)


_I2_TABLES = (
    "FormatRegistry", "StoreState", "ChangeSet", "SourceIdentity", "CatalogVersion",
    "CatalogRevision", "Release", "ReleaseSource", "RecordContract", "UseCase",
    "AssignmentRevision", "SourceSnapshot", "Dataset", "DatasetState", "IngestRun",
    "CalculationRun", "ExecutionBinding", "BindingRevision", "ManagedRecord",
    "RecordRevision", "RecordSegment", "RelationshipEndpoint", "EvidenceLink",
    "DatasetRecord", "DatasetMember", "GroupHistory", "HistoryStatus", "AuditTarget",
    "MutationReceipt",
)
_IMPORT_TABLES = (
    "MetadataCatalogChange", "MetadataCatalogRevision", "ArtifactRevision",
    "MetadataCatalogHead", "CommitReceipt", "UnknownImportFence",
)
_LEGACY_COUNTS = (
    ("DemoCatalog", 1), ("DemoExtension", 1), ("DemoImportReceipt", 2),
    ("DemoPublicationExtension", 1), ("DemoRecord", 6), ("DemoPublishedCatalog", 0),
    ("DemoPublicationEvent", 0), ("SourceCatalogArtifact", 1),
    ("SourceCatalogImportReceipt", 1), ("CatalogVersion", 0),
)
_EXPECTED_COUNTS = _LEGACY_COUNTS
_PROTECTED_TABLES = ("SourceCatalogArtifact", "SourceCatalogImportReceipt")
_EXPECTED_PROTECTED_COUNTS = {
    "SourceCatalogArtifact": 1, "SourceCatalogImportReceipt": 1,
}
_COUNT_TABLES = tuple(
    [("dbo", name) for name, _ in _LEGACY_COUNTS]
    + [("ontology_i2", name) for name in _I2_TABLES]
    + [("ontology_catalog_import", name) for name in _IMPORT_TABLES]
)
_PRE_MIGRATION_COUNT_TABLES = tuple(
    [("dbo", name) for name, _ in _LEGACY_COUNTS]
    + [("ontology_i2", name) for name in _I2_TABLES]
)
_EXPECTED_PRE_MIGRATION_INVENTORY = tuple(sorted(
    [("dbo", name) for name, _ in _LEGACY_COUNTS]
    + [("ontology_i2", name) for name in _I2_TABLES]
))
_EXPECTED_INVENTORY = tuple(sorted(
    list(_EXPECTED_PRE_MIGRATION_INVENTORY)
    + [("ontology_catalog_import", name) for name in _IMPORT_TABLES]
))
