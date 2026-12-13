"""Disabled I2 SQL implementation of I1's injected repository/audit protocols.

All SQL is static or assembled solely from module-owned table/column constants;
all values are parameters. No driver, environment, filesystem, SQLite, HTTP,
credentials, connect function, default client or startup hook is imported.
See sql_contract for the intentionally closed capability list.

Use a NEW command-bound repository per mutation. apply_group remains unchanged:
snapshot locks/checks generation before receipt/effects; its stamp is allocated
transactionally; audit.stage and repository.stage use the same SqlSession.
SQL's default clock increments by one. Inject TransactionalClock in offline
tests for illustrative checkpoints 10/25; those are not SQL sequence claims.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from adapters.sql_profile import (
    GovernmentDatabaseProfile, SqlSession, SyntheticSqlClient, begin,
)
from operational_history import (
    GroupCommand, HistoryGap, HistoryState, Inspection, MutationResult,
    RecordedStamp, apply_group, inspect_record, validate_history,
)
from operational_records import (
    MAX_BYTES, MAX_INTEGER, OperationalError, OperationalValidator, canonical_bytes, decode_json,
    digest, qualified_identity, require,
)
from sql_contract import (
    FORMAT, PHYSICAL_VERSION, AuthorityFence, CurrentAdmission, RetainedFormat,
    Selection, sql_request_hash,
)


MAX_HISTORY_BYTES = 8 * MAX_BYTES
_SAFE_CODES = frozenset({
    "validation-failed", "request-too-large", "contract-unsupported", "duplicate-json-key",
    "store-generation-conflict", "revision-conflict", "capacity-unavailable",
    "checkpoint-conflict", "recorded-time-conflict", "request-id-conflict",
    "immutable-reference-conflict", "identity-mismatch", "identity-collision",
    "integrity-mismatch", "history-unavailable", "source-declaration-mismatch",
    "release-unavailable", "lineage-mismatch", "effective-state-unavailable",
    "selector-invalid", "audit-unavailable", "commit-outcome-unknown",
    "transaction-state-invalid", "schema-incompatible", "authority-unavailable",
    "admission-denied", "assignment-conflict", "binding-conflict", "binding-unavailable",
    "storage-unavailable", "receipt-unavailable", "profile-denied",
})


def _safe_error(error: OperationalError) -> OperationalError:
    return OperationalError(error.code if type(error.code) is str and error.code in _SAFE_CODES
                            else "storage-unavailable")

# These are versioned physical projections, NOT schema or property authorities.
# Exact complete catalog/record/segment bytes remain the I1 authority.
_COLUMNS = {
    "ChangeSet": "change_seq request_id store_generation recorded_at actor_ref namespace_uid origin request_hash change_hash previous_audit_hash audit_hash envelope",
    "SourceIdentity": "source_uid tenant_uid workspace_uid source_id source_bytes",
    "CatalogVersion": "version_uid head_revision",
    "CatalogRevision": "version_uid revision change_seq state document_bytes document_hash",
    "Release": "release_uid version_uid published_revision canonical_bytes release_hash hash_domain approval_origin",
    "ReleaseSource": "release_uid source_uid declaration_bytes",
    "RecordContract": "contract_uid release_uid source_uid contract_bytes",
    "UseCase": "use_case_uid head_revision",
    "AssignmentRevision": "use_case_uid revision change_seq release_uid release_hash action prior_revision",
    "SourceSnapshot": "snapshot_uid source_uid manifest_hash snapshot_bytes",
    "Dataset": "dataset_uid release_uid source_uid snapshot_uid manifest_hash dataset_bytes status",
    "DatasetState": "dataset_uid revision change_seq status",
    "IngestRun": "ingest_uid snapshot_uid provenance_bytes origin",
    "CalculationRun": "calculation_uid dataset_uid ingest_uid provenance_bytes",
    "ExecutionBinding": "binding_uid use_case_uid source_uid head_revision",
    "BindingRevision": "binding_uid revision change_seq use_case_uid assignment_revision source_uid release_uid dataset_uid dataset_manifest_hash snapshot_uid snapshot_manifest_hash action prior_revision",
    "ManagedRecord": "record_uid source_uid record_kind definition_uid evidence_kind key_hash identity_bytes head_revision",
    "RecordRevision": "record_uid revision change_seq release_uid contract_uid prior_revision correction_of_revision content_hash record_bytes",
    "RecordSegment": "record_uid revision segment_no segment_bytes snapshot_uid ingest_uid calculation_uid",
    "RelationshipEndpoint": "record_uid revision segment_no direction entity_record_uid",
    "EvidenceLink": "record_uid revision segment_no ordinal input_record_uid input_revision input_segment_no role",
    "DatasetRecord": "dataset_uid record_uid selected_revision",
    "DatasetMember": "dataset_uid record_uid revision segment_no",
    "GroupHistory": "group_uid change_seq format_id group_bytes",
    "HistoryStatus": "group_uid completeness gaps_bytes",
    "AuditTarget": "change_seq ordinal target_kind target_uid before_hash after_hash",
    "MutationReceipt": "request_id store_generation request_hash receipt_bytes receipt_hash",
}


class TransactionalClock(Protocol):
    """Must advance the locked StoreState.last_change in the supplied session.

    Failure/rollback must restore it. Test collaborators may supply 10/25 and
    test instants, but must also stage that advance in the mocked transaction.
    No command may choose its own recorded timestamp/checkpoint.
    """

    def allocate(self, session: SqlSession, generation: str,
                 after: int) -> RecordedStamp: ...


class SqlClock:
    def allocate(self, session: SqlSession, generation: str,
                 after: int) -> RecordedStamp:
        rows = session.fetch(
            "UPDATE ontology_i2.StoreState SET last_change=last_change+1 "
            "OUTPUT inserted.last_change,"
            "CONVERT(varchar(26),CAST(SYSUTCDATETIME() AS datetime2(6)),126)+'Z' "
            "WHERE singleton=1 AND store_generation=? AND last_change=? "
            "AND restore_mode=0 AND last_change<9007199254740991",
            (generation, after), max_rows=1,
        )
        require(type(rows) is tuple and len(rows) == 1 and len(rows[0]) == 2,
                "checkpoint-conflict")
        return RecordedStamp(*rows[0])


@dataclass(frozen=True, repr=False)
class SqlDependencies:
    """Explicit construction only. All collaborators must be synthetic/offline.

    Retained artifact fingerprints must match the installed trusted validator.
    There is no live-mode flag; replacing these with real clients is NOT an
    authorized deployment or a substitute for transaction-owning SQL routines.
    """

    client: SyntheticSqlClient
    profile: GovernmentDatabaseProfile
    allowlist: frozenset[tuple[str, str]]
    validator: OperationalValidator
    retained_format: RetainedFormat
    admission: CurrentAdmission
    fence: AuthorityFence
    clock: TransactionalClock

    def __post_init__(self) -> None:
        self.profile.validate(self.allowlist)
        require(all(item is not None for item in (
            self.client, self.validator, self.admission, self.fence, self.clock,
        )), "storage-unavailable")
        self.retained_format.encoded()
        require(self.retained_format.operational_schema_hash == self.validator.schema_hash,
                "schema-incompatible")
        require(self.retained_format.catalog_schema_hash == digest(self.validator._catalog.schema),
                "schema-incompatible")


class SqlGroupRepository:
    """Command-bound implementation of GroupRepository, one transaction only."""

    def __init__(self, command: GroupCommand, *, selection: Selection,
                 dependencies: SqlDependencies):
        self.command = command
        self.selection = selection
        self.dependencies = dependencies
        self.proposal = decode_json(command.proposal)
        require("change" not in self.proposal)
        # Structural validation is ultimately I1's validator, after clock
        # allocation. This early parse neither effects nor trusts a proposal.
        try:
            from operational_history import _uuid
            _uuid(self.proposal["group_uid"])
        except (KeyError, TypeError):
            raise OperationalError("validation-failed") from None
        self.operation_hash = sql_request_hash(command, selection)
        self.operation = "append-direct-dependency-group"
        self._used = False

    def transaction(self) -> "SqlGroupTransaction":
        require(not self._used, "transaction-state-invalid")
        self._used = True
        return SqlGroupTransaction(self)


class SqlGroupAudit:
    """Only SQL-owned transactions are permitted; no diagnostic-log substitute."""

    def stage(self, transaction: Any, committed_group: bytes) -> str:
        require(type(transaction) is SqlGroupTransaction, "audit-unavailable")
        return transaction.stage_audit(committed_group)


class SqlGroupTransaction:
    def __init__(self, repository: SqlGroupRepository):
        self.repository = repository
        self.d = repository.dependencies
        self.session: SqlSession | None = None
        self.state: HistoryState | None = None
        self.stamp: RecordedStamp | None = None
        self.audit_bytes: bytes | None = None
        self.audit_hash: str | None = None
        self.staged = False
        self.committed = False
        self.commit_attempted = False
        self.ticket: str | None = None
        self._closed = False

    def __enter__(self) -> "SqlGroupTransaction":
        require(self.session is None, "transaction-state-invalid")
        self.session = begin(self.d.client, self.d.profile, self.d.allowlist)
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        cleanup_failed = False
        try:
            if not self.committed:
                try:
                    self._session().rollback()
                    if self.ticket is not None and not self.commit_attempted:
                        require(self.d.fence.aborted(self.ticket) is True,
                                "authority-unavailable")
                except Exception:
                    cleanup_failed = True
        finally:
            try:
                self._session().close()
            except Exception:
                cleanup_failed = True
            self._closed = True
        if cleanup_failed:
            raise OperationalError("commit-outcome-unknown") from None
        return False

    def _session(self) -> SqlSession:
        require(self.session is not None and not self._closed, "transaction-state-invalid")
        return self.session

    def _fetch(self, sql: str, values: tuple = (), limit: int = 1, *,
               boolean_columns: frozenset[int] = frozenset()) -> tuple:
        try:
            rows = self._session().fetch(sql, values, max_rows=limit)
        except Exception:
            raise OperationalError("storage-unavailable") from None
        require(type(rows) is tuple and len(rows) <= limit
                and all(type(row) is tuple for row in rows), "capacity-unavailable")
        # Typed boundary: bool != int, float != integer; do not let Python tuple
        # equality silently admit forged heads/checkpoints or receipt selectors.
        for row in rows:
            for column, value in enumerate(row):
                require(value is None or type(value) in {str, int, bytes}
                        or type(value) is bool and column in boolean_columns,
                        "integrity-mismatch")
                if type(value) is int:
                    require(0 <= value <= MAX_INTEGER, "integrity-mismatch")
                elif type(value) is bytes:
                    require(len(value) <= MAX_BYTES, "capacity-unavailable")
                elif type(value) is str:
                    require(len(value) <= 16384, "capacity-unavailable")
        return rows

    def _one(self, sql: str, values: tuple = (), *,
             boolean_columns: frozenset[int] = frozenset()) -> tuple | None:
        rows = self._fetch(sql, values, 2, boolean_columns=boolean_columns)
        require(len(rows) <= 1, "integrity-mismatch")
        return rows[0] if rows else None

    def _execute(self, sql: str, values: tuple) -> None:
        try:
            affected = self._session().execute(sql, values)
        except Exception:
            raise OperationalError("storage-unavailable") from None
        require(type(affected) is int and affected == 1, "revision-conflict")

    def _insert(self, table: str, *values: Any) -> None:
        columns = _COLUMNS[table].split()
        require(len(columns) == len(values), "transaction-state-invalid")
        sql = (f"INSERT INTO ontology_i2.{table} ({','.join(columns)}) "
               f"VALUES ({','.join('?' for _ in columns)})")
        self._execute(sql, tuple(values))

    def _admit(self, group: bytes | None) -> None:
        r = self.repository
        try:
            require(self.d.admission.admit(
                operation=r.operation, operation_hash=r.operation_hash,
                actor_ref=r.command.actor_ref, generation=r.command.expected_store_generation,
                selection=r.selection, group=group,
            ) == r.operation_hash, "admission-denied")
        except Exception:
            raise OperationalError("admission-denied") from None

    def _fence_check(self, generation: str) -> None:
        try:
            require(self.d.fence.check(generation) is True, "authority-unavailable")
        except Exception:
            raise OperationalError("authority-unavailable") from None

    def _control(self) -> tuple[str, int]:
        r = self.repository
        # Absolutely first storage operation: lock and compare generation.
        row = self._one(
            "SELECT store_generation,last_change,physical_schema_version,format_id,restore_mode "
            "FROM ontology_i2.StoreState WITH (UPDLOCK,HOLDLOCK) WHERE singleton=1",
            boolean_columns=frozenset({4}),
        )
        require(row is not None and len(row) == 5, "storage-unavailable")
        generation, checkpoint, version, format_id, restore = row
        require(generation == r.command.expected_store_generation, "store-generation-conflict")
        require(version == PHYSICAL_VERSION and format_id == FORMAT, "schema-incompatible")
        require(restore is False or type(restore) is int and restore == 0,
                "authority-unavailable")
        from operational_history import _counter
        _counter(checkpoint)
        self._fence_check(generation)
        retained = self._one(
            "SELECT format_bytes,format_hash FROM ontology_i2.FormatRegistry WHERE format_id=?",
            (FORMAT,),
        )
        encoded = self.d.retained_format.encoded()
        require(retained == (encoded, digest(decode_json(encoded))), "schema-incompatible")
        self._admit(None)
        return generation, checkpoint

    def snapshot(self) -> HistoryState:
        require(self.state is None, "transaction-state-invalid")
        generation, checkpoint = self._control()
        # I1 itself refuses replay. Receipt interpretation is a separate read;
        # no repeated command allocates a stamp or reexecutes.
        require(self._one(
            "SELECT request_id FROM ontology_i2.MutationReceipt WHERE request_id=?",
            (self.repository.command.request_id,),
        ) is None, "request-id-conflict")
        self.state = self._history(generation, checkpoint)
        groups = validate_history(self.state, self.d.validator)
        if groups:
            self._check_dependencies(groups[-1], current=True)
            self._verify_records(groups[-1], heads=True)
        return self.state

    def _history(self, generation: str, checkpoint: int) -> HistoryState:
        group_uid = self.repository.proposal["group_uid"]
        rows = self._fetch(
            "SELECT change_seq,format_id,group_bytes FROM ontology_i2.GroupHistory "
            "WHERE group_uid=? AND change_seq<=? ORDER BY change_seq",
            (group_uid, checkpoint), 65,
        )
        require(len(rows) <= 64, "capacity-unavailable")
        require(all(len(row) == 3 and row[1] == FORMAT and type(row[2]) is bytes
                    and len(row[2]) <= MAX_BYTES for row in rows), "schema-incompatible")
        require(sum(len(row[2]) for row in rows) <= MAX_HISTORY_BYTES, "capacity-unavailable")
        previous = -1
        for seq, _, encoded in rows:
            group = decode_json(encoded)
            require(group["group_uid"] == group_uid and group["change"]["change_seq"] == seq
                    and seq > previous, "integrity-mismatch")
            audit = self._one(
                "SELECT store_generation,namespace_uid,request_id,change_hash,audit_hash,envelope "
                "FROM ontology_i2.ChangeSet WHERE change_seq=?", (seq,),
            )
            require(audit is not None and len(audit) == 6 and audit[:4] == (
                generation, self.repository.selection.namespace_uid,
                group["change"]["request_id"], group["change"]["change_hash"],
            ), "integrity-mismatch")
            envelope = decode_json(audit[5])
            require(canonical_bytes(envelope) == audit[5] and digest(envelope) == audit[4]
                    and canonical_bytes(envelope["group"]) == encoded
                    and envelope["selection"]["namespace_uid"]
                    == self.repository.selection.namespace_uid, "integrity-mismatch")
            previous = seq
        status = self._one(
            "SELECT completeness,gaps_bytes FROM ontology_i2.HistoryStatus WHERE group_uid=?",
            (group_uid,),
        )
        if status is None:
            require(not rows, "history-unavailable")
            return HistoryState(generation, checkpoint)
        require(len(status) == 2 and type(status[1]) is bytes, "history-unavailable")
        doc = decode_json(status[1])
        require(set(doc) == {"gaps"} and type(doc["gaps"]) is list and len(doc["gaps"]) <= 20,
                "history-unavailable")
        gaps = tuple(HistoryGap(**gap) for gap in doc["gaps"])
        return HistoryState(generation, checkpoint, tuple(row[2] for row in rows), status[0], gaps)

    def allocate_stamp(self) -> RecordedStamp:
        require(self.state is not None and self.stamp is None, "transaction-state-invalid")
        try:
            self.stamp = self.d.clock.allocate(
                self._session(), self.state.store_generation, self.state.committed_checkpoint,
            )
        except Exception:
            raise OperationalError("storage-unavailable") from None
        require(type(self.stamp) is RecordedStamp
                and self.stamp.change_seq > self.state.committed_checkpoint, "checkpoint-conflict")
        return self.stamp

    def _release_source(self, group: dict) -> bytes:
        declarations = [item for item in group["release"]["document"]["sources"]
                        if item["id"] == group["source"]["source_id"]]
        require(len(declarations) == 1, "source-declaration-mismatch")
        return canonical_bytes(declarations[0])

    def _check_release(self, group: dict, *, inspection: bool = False) -> None:
        release, source = group["release"], group["source"]
        row = self._one(
            "SELECT version_uid,published_revision,canonical_bytes,release_hash,hash_domain,approval_origin "
            "FROM ontology_i2.Release WHERE release_uid=?", (release["release_uid"],),
        )
        require(row == (
            release["version_uid"], release["published_revision"],
            canonical_bytes(release["document"]), release["release_hash"],
            release["hash_domain"], "mock-import",
        ), "release-unavailable")
        catalog = self._one(
            "SELECT v.head_revision,r.state,r.document_bytes,r.document_hash "
            "FROM ontology_i2.CatalogVersion v JOIN ontology_i2.CatalogRevision r "
            "ON r.version_uid=v.version_uid AND r.revision=v.head_revision WHERE v.version_uid=?",
            (release["version_uid"],),
        )
        require(catalog is not None and len(catalog) == 4
                and catalog[0] == self.repository.selection.expected_catalog_revision,
                "release-unavailable")
        require(self._one(
            "SELECT MAX(revision) FROM ontology_i2.CatalogRevision WHERE version_uid=?",
            (release["version_uid"],),
        ) == (catalog[0],), "integrity-mismatch")
        if inspection and catalog[1] == "retired":
            # Retirement is a separate envelope, not an overlay on released bytes.
            require(catalog[0] > release["published_revision"], "integrity-mismatch")
        else:
            require(catalog[1:] == (
                "published", canonical_bytes(release["document"]), release["release_hash"],
            ), "release-unavailable")
        require(self._one(
            "SELECT state,document_bytes,document_hash FROM ontology_i2.CatalogRevision "
            "WHERE version_uid=? AND revision=?",
            (release["version_uid"], release["published_revision"]),
        ) == ("published", canonical_bytes(release["document"]), release["release_hash"]),
            "integrity-mismatch")
        # This slice does not reinterpret retirement overlays as release bytes.
        require(self._one(
            "SELECT tenant_uid,workspace_uid,source_id,source_bytes "
            "FROM ontology_i2.SourceIdentity WHERE source_uid=?",
            (source["source_uid"],),
        ) == (source["tenant_uid"], source["workspace_uid"], source["source_id"],
              canonical_bytes(source)), "identity-mismatch")
        require(self._one(
            "SELECT declaration_bytes FROM ontology_i2.ReleaseSource WHERE release_uid=? AND source_uid=?",
            (release["release_uid"], source["source_uid"]),
        ) == (self._release_source(group),), "source-declaration-mismatch")
        for contract in group["contracts"]:
            require(self._one(
                "SELECT release_uid,source_uid,contract_bytes FROM ontology_i2.RecordContract WHERE contract_uid=?",
                (contract["contract_uid"],),
            ) == (release["release_uid"], source["source_uid"], canonical_bytes(contract)),
                "contract-unsupported")

    def _check_dependencies(self, group: dict, *, current: bool,
                            inspection: bool = False) -> None:
        self._check_release(group, inspection=inspection)
        r, s = self.repository, self.repository.selection
        dataset, snapshot = group["dataset"], group["snapshot"]
        require(self._one(
            "SELECT source_uid,manifest_hash,snapshot_bytes FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=?",
            (snapshot["snapshot_uid"],),
        ) == (snapshot["source_uid"], snapshot["manifest_hash"], canonical_bytes(snapshot)),
            "source-declaration-mismatch")
        row = self._one(
            "SELECT release_uid,source_uid,snapshot_uid,manifest_hash,dataset_bytes,status "
            "FROM ontology_i2.Dataset WHERE dataset_uid=?", (dataset["dataset_uid"],),
        )
        require(row is not None and len(row) == 6 and row[:5] == (
            dataset["release_uid"], dataset["source_uid"], dataset["snapshot_uid"],
            dataset["manifest_hash"], canonical_bytes(dataset),
        ) and row[5] == "sealed",
                "binding-unavailable")
        # Current withdrawal blocks disclosure even when the requested checkpoint
        # predates it. Reconcile the current projection with retained state in
        # this same transaction; an old seal cannot override a later withdrawal.
        # Only the original revision-1 seal is supported by this bounded writer;
        # reseal/other state transitions require a separately qualified reader.
        require(self._one(
            "SELECT TOP (1) revision,change_seq,status FROM ontology_i2.DatasetState "
            "WHERE dataset_uid=? ORDER BY revision DESC",
            (dataset["dataset_uid"],),
        ) == (1, group["change"]["change_seq"], "sealed"), "binding-unavailable")
        provenance = group["provenance"]
        require(self._one(
            "SELECT snapshot_uid,provenance_bytes,origin FROM ontology_i2.IngestRun WHERE ingest_uid=?",
            (provenance["ingest_uid"],),
        ) == (snapshot["snapshot_uid"], canonical_bytes(provenance), "mock-import"),
            "lineage-mismatch")
        require(self._one(
            "SELECT dataset_uid,ingest_uid,provenance_bytes FROM ontology_i2.CalculationRun WHERE calculation_uid=?",
            (provenance["calculation_uid"],),
        ) == (dataset["dataset_uid"], provenance["ingest_uid"], canonical_bytes(provenance)),
            "lineage-mismatch")
        if not current:
            return
        assignment = self._one(
            "SELECT u.head_revision,a.release_uid,a.release_hash,a.action "
            "FROM ontology_i2.UseCase u JOIN ontology_i2.AssignmentRevision a "
            "ON a.use_case_uid=u.use_case_uid AND a.revision=u.head_revision "
            "WHERE u.use_case_uid=?", (s.use_case_uid,),
        )
        require(assignment == (
            s.expected_assignment_revision, group["release"]["release_uid"],
            group["release"]["release_hash"], "assign",
        ), "assignment-conflict")
        require(self._one(
            "SELECT MAX(revision) FROM ontology_i2.AssignmentRevision WHERE use_case_uid=?",
            (s.use_case_uid,),
        ) == (s.expected_assignment_revision,), "assignment-conflict")
        binding = self._one(
            "SELECT b.head_revision,v.use_case_uid,v.assignment_revision,v.source_uid,v.release_uid,"
            "v.dataset_uid,v.dataset_manifest_hash,v.snapshot_uid,v.snapshot_manifest_hash,v.action "
            "FROM ontology_i2.ExecutionBinding b JOIN ontology_i2.BindingRevision v "
            "ON v.binding_uid=b.binding_uid AND v.revision=b.head_revision "
            "WHERE b.binding_uid=? AND b.use_case_uid=? AND b.source_uid=?",
            (s.binding_uid, s.use_case_uid, group["source"]["source_uid"]),
        )
        require(binding == (
            s.expected_binding_revision, s.use_case_uid, s.expected_assignment_revision,
            group["source"]["source_uid"], group["release"]["release_uid"],
            dataset["dataset_uid"], dataset["manifest_hash"], snapshot["snapshot_uid"],
            snapshot["manifest_hash"], "bind",
        ), "binding-conflict")
        require(self._one(
            "SELECT MAX(revision) FROM ontology_i2.BindingRevision WHERE binding_uid=?",
            (s.binding_uid,),
        ) == (s.expected_binding_revision,), "binding-conflict")

    def _check_inspection_selection(self, groups: tuple[dict, ...], *,
                                    checkpoint: int) -> None:
        """Validate current CAS heads and the independently resolved as-of pin.

        I2 only writes one first assignment and a bind bundled with each group.
        Reassignment, unassign/unbind and independently moved pins fail closed.
        The applicable as-of binding is validated here, NOT used to replace an
        explicitly selected historical dataset in inspect_record.
        """
        require(bool(groups), "history-unavailable")
        self._check_dependencies(groups[-1], current=True, inspection=True)
        s = self.repository.selection
        require(s.expected_assignment_revision == 1, "assignment-conflict")
        require(s.expected_binding_revision == len(groups), "binding-conflict")
        assignment = self._one(
            "SELECT TOP (1) revision,change_seq,release_uid,release_hash,action,prior_revision "
            "FROM ontology_i2.AssignmentRevision WHERE use_case_uid=? AND change_seq<=? "
            "ORDER BY revision DESC", (s.use_case_uid, checkpoint),
        )
        binding = self._one(
            "SELECT TOP (1) revision,change_seq,use_case_uid,assignment_revision,source_uid,"
            "release_uid,dataset_uid,dataset_manifest_hash,snapshot_uid,snapshot_manifest_hash,"
            "action,prior_revision FROM ontology_i2.BindingRevision "
            "WHERE binding_uid=? AND change_seq<=? ORDER BY revision DESC",
            (s.binding_uid, checkpoint),
        )
        eligible = [group for group in groups if group["change"]["change_seq"] <= checkpoint]
        if not eligible:
            # Before the captured baseline there was no SQL assignment/binding;
            # retain I1's unavailable result, never invent a pin or an event.
            require(assignment is None and binding is None, "history-unavailable")
            return
        first, bound = groups[0], eligible[-1]
        release, source = bound["release"], bound["source"]
        dataset, snapshot = bound["dataset"], bound["snapshot"]
        require(assignment == (
            1, first["change"]["change_seq"], release["release_uid"],
            release["release_hash"], "assign", 0,
        ) and s.expected_assignment_revision == 1, "assignment-conflict")
        revision = len(eligible)
        require(revision <= s.expected_binding_revision and binding == (
            revision, bound["change"]["change_seq"], s.use_case_uid, 1, source["source_uid"],
            release["release_uid"], dataset["dataset_uid"], dataset["manifest_hash"],
            snapshot["snapshot_uid"], snapshot["manifest_hash"], "bind", revision - 1,
        ), "binding-conflict")
        self._check_dependencies(bound, current=False, inspection=True)

    def stage_audit(self, committed_group: bytes) -> str:
        require(self.state is not None and self.stamp is not None and self.audit_bytes is None,
                "transaction-state-invalid")
        group = self.d.validator.validate(committed_group)
        require(canonical_bytes(group) == committed_group, "integrity-mismatch")
        change = group["change"]
        r = self.repository
        require(change["change_seq"] == self.stamp.change_seq
                and change["recorded_at"] == self.stamp.recorded_at
                and change["store_generation"] == self.state.store_generation
                and change["request_id"] == r.command.request_id
                and canonical_bytes({k: v for k, v in group.items() if k != "change"})
                == canonical_bytes(r.proposal), "integrity-mismatch")
        previous_audit = self._one(
            "SELECT last_audit_hash FROM ontology_i2.StoreState WHERE singleton=1",
        )
        require(previous_audit is not None and len(previous_audit) == 1, "audit-unavailable")
        previous_audit_hash = previous_audit[0]
        if self.state.committed_checkpoint == 0:
            require(previous_audit_hash is None, "integrity-mismatch")
        else:
            require(self._one(
                "SELECT audit_hash FROM ontology_i2.ChangeSet WHERE change_seq=?",
                (self.state.committed_checkpoint,),
            ) == (previous_audit_hash,) and type(previous_audit_hash) is str,
                "integrity-mismatch")
        envelope_document = {
            "domain": "ontology-i2-audit-v1", "group": group,
            "selection": r.selection.document(), "sql_request_hash": r.operation_hash,
            "previous_audit_hash": previous_audit_hash,
        }
        envelope = canonical_bytes(envelope_document)
        self.audit_hash = digest(envelope_document)
        self._insert("ChangeSet", change["change_seq"], change["request_id"],
                     change["store_generation"], change["recorded_at"], change["actor_ref"],
                     r.selection.namespace_uid, "mock-import", r.operation_hash, change["change_hash"],
                     previous_audit_hash, self.audit_hash, envelope)
        self._execute(
            "UPDATE ontology_i2.StoreState SET last_audit_hash=? WHERE singleton=1 "
            "AND store_generation=? AND ((last_audit_hash=?) "
            "OR (last_audit_hash IS NULL AND ? IS NULL))",
            (self.audit_hash, self.state.store_generation, previous_audit_hash, previous_audit_hash),
        )
        previous = decode_json(self.state.groups[-1]) if self.state.groups else None
        targets = [
            ("catalog", group["release"]["version_uid"],
             group["release"]["release_hash"] if previous else None, group["release"]["release_hash"]),
            ("assignment", r.selection.use_case_uid,
             digest(previous["release"]) if previous else None, digest(group["release"])),
            ("binding", r.selection.binding_uid,
             digest(previous["dataset"]) if previous else None, digest(group["dataset"])),
            ("dataset", group["dataset"]["dataset_uid"], None, group["dataset"]["manifest_hash"]),
        ]
        old = {item["record_uid"]: item for item in previous["records"]} if previous else {}
        targets.extend(
            ("record", item["record_uid"], old.get(item["record_uid"], {}).get("content_hash"),
             item["content_hash"]) for item in group["records"]
        )
        for ordinal, target in enumerate(targets, 1):
            self._insert("AuditTarget", change["change_seq"], ordinal, *target)
        self.audit_bytes = committed_group
        return change["change_hash"]

    def _import_release(self, group: dict) -> None:
        r, s = self.repository, self.repository.selection
        release, source = group["release"], group["source"]
        require(not self.state.groups and s.import_release
                and s.expected_assignment_revision == 0 and s.expected_binding_revision == 0,
                "contract-unsupported")
        require(release["published_revision"] == s.expected_catalog_revision == 1,
                "contract-unsupported")
        # No upsert/merge of a preexisting release or unrelated identity.
        require(self._one("SELECT version_uid FROM ontology_i2.CatalogVersion WHERE version_uid=?",
                          (release["version_uid"],)) is None, "immutable-reference-conflict")
        row = self._one(
            "SELECT tenant_uid,workspace_uid,source_id,source_bytes "
            "FROM ontology_i2.SourceIdentity WHERE source_uid=?", (source["source_uid"],),
        )
        if row is None:
            self._insert("SourceIdentity", source["source_uid"], source["tenant_uid"],
                         source["workspace_uid"], source["source_id"], canonical_bytes(source))
        else:
            require(row == (source["tenant_uid"], source["workspace_uid"], source["source_id"],
                            canonical_bytes(source)), "identity-mismatch")
        self._insert("CatalogVersion", release["version_uid"], None)
        self._insert("CatalogRevision", release["version_uid"], 1, self.stamp.change_seq,
                     "published", canonical_bytes(release["document"]), release["release_hash"])
        self._execute("UPDATE ontology_i2.CatalogVersion SET head_revision=? "
                      "WHERE version_uid=? AND head_revision IS NULL", (1, release["version_uid"]))
        self._insert("Release", release["release_uid"], release["version_uid"], 1,
                     canonical_bytes(release["document"]), release["release_hash"],
                     release["hash_domain"], "mock-import")
        self._insert("ReleaseSource", release["release_uid"], source["source_uid"],
                     self._release_source(group))
        for contract in group["contracts"]:
            self._insert("RecordContract", contract["contract_uid"], release["release_uid"],
                         source["source_uid"], canonical_bytes(contract))
        require(self._one("SELECT head_revision FROM ontology_i2.UseCase WHERE use_case_uid=?",
                          (s.use_case_uid,)) in (None, (0,)), "assignment-conflict")
        existing = self._one("SELECT head_revision FROM ontology_i2.UseCase WHERE use_case_uid=?",
                             (s.use_case_uid,))
        if existing is None:
            self._insert("UseCase", s.use_case_uid, 0)
        self._insert("AssignmentRevision", s.use_case_uid, 1, self.stamp.change_seq,
                     release["release_uid"], release["release_hash"], "assign", 0)
        self._execute("UPDATE ontology_i2.UseCase SET head_revision=? "
                      "WHERE use_case_uid=? AND head_revision=?", (1, s.use_case_uid, 0))

    def _stage_dataset(self, group: dict) -> None:
        snapshot, dataset, provenance = group["snapshot"], group["dataset"], group["provenance"]
        existing = self._one(
            "SELECT source_uid,manifest_hash,snapshot_bytes FROM ontology_i2.SourceSnapshot WHERE snapshot_uid=?",
            (snapshot["snapshot_uid"],),
        )
        expected = (snapshot["source_uid"], snapshot["manifest_hash"], canonical_bytes(snapshot))
        if existing is None:
            self._insert("SourceSnapshot", snapshot["snapshot_uid"], *expected)
        else:
            require(existing == expected, "immutable-reference-conflict")
        require(self._one("SELECT dataset_uid FROM ontology_i2.Dataset WHERE dataset_uid=?",
                          (dataset["dataset_uid"],)) is None, "immutable-reference-conflict")
        self._insert("Dataset", dataset["dataset_uid"], dataset["release_uid"], dataset["source_uid"],
                     dataset["snapshot_uid"], dataset["manifest_hash"], canonical_bytes(dataset), "sealed")
        self._insert("DatasetState", dataset["dataset_uid"], 1, self.stamp.change_seq, "sealed")
        self._insert("IngestRun", provenance["ingest_uid"], snapshot["snapshot_uid"],
                     canonical_bytes(provenance), "mock-import")
        self._insert("CalculationRun", provenance["calculation_uid"], dataset["dataset_uid"],
                     provenance["ingest_uid"], canonical_bytes(provenance))

    def _stage_records(self, group: dict) -> None:
        # Bootstrap every identity before edges; insert all segments before links.
        for record in group["records"]:
            identity = qualified_identity(group, record)
            old = self._one("SELECT identity_bytes,head_revision FROM ontology_i2.ManagedRecord WHERE record_uid=?",
                            (record["record_uid"],))
            if record["revision"] == 1:
                require(old is None, "revision-conflict")
                # The unique key is a digest accelerator, never an identity proof.
                collision = self._one(
                    "SELECT identity_bytes FROM ontology_i2.ManagedRecord "
                    "WHERE source_uid=? AND record_kind=? AND key_hash=? "
                    "AND (definition_uid=? OR (definition_uid IS NULL AND evidence_kind=?))",
                    (record["source_uid"], record["kind"], record["key_hash"],
                     record["definition_uid"], record["evidence_kind"]),
                )
                require(collision is None, "identity-collision")
                self._insert("ManagedRecord", record["record_uid"], record["source_uid"], record["kind"],
                             record["definition_uid"], record["evidence_kind"], record["key_hash"], identity, None)
            else:
                require(old == (identity, record["revision"] - 1), "revision-conflict")
            self._insert("RecordRevision", record["record_uid"], record["revision"], self.stamp.change_seq,
                         record["release_uid"], record["contract_uid"], record["prior_revision"],
                         record["correction_of_revision"], record["content_hash"], canonical_bytes(record))
            if record["revision"] == 1:
                self._execute("UPDATE ontology_i2.ManagedRecord SET head_revision=? "
                              "WHERE record_uid=? AND head_revision IS NULL",
                              (1, record["record_uid"]))
            else:
                self._execute("UPDATE ontology_i2.ManagedRecord SET head_revision=? "
                              "WHERE record_uid=? AND head_revision=?",
                              (record["revision"], record["record_uid"], record["revision"] - 1))
            self._insert("DatasetRecord", group["dataset"]["dataset_uid"],
                         record["record_uid"], record["revision"])
            for segment in record["segments"]:
                self._insert("RecordSegment", record["record_uid"], record["revision"],
                             segment["segment_no"], canonical_bytes(segment), segment["snapshot_uid"],
                             segment["ingest_uid"], segment["calculation_uid"])
                self._insert("DatasetMember", group["dataset"]["dataset_uid"],
                             record["record_uid"], record["revision"], segment["segment_no"])
        for record in group["records"]:
            for segment in record["segments"]:
                prefix = (record["record_uid"], record["revision"], segment["segment_no"])
                for endpoint in segment["endpoints"]:
                    self._insert("RelationshipEndpoint", *prefix, endpoint["direction"], endpoint["record_uid"])
                for ordinal, link in enumerate(segment["input_links"], 1):
                    self._insert("EvidenceLink", *prefix, ordinal, link["record_uid"],
                                 link["revision"], link["segment_no"], link["role"])

    def _stage_binding(self, group: dict) -> None:
        s = self.repository.selection
        source, release, dataset, snapshot = (group[key] for key in ("source", "release", "dataset", "snapshot"))
        row = self._one(
            "SELECT head_revision FROM ontology_i2.ExecutionBinding "
            "WHERE binding_uid=? AND use_case_uid=? AND source_uid=?",
            (s.binding_uid, s.use_case_uid, source["source_uid"]),
        )
        if s.expected_binding_revision == 0:
            require(row is None, "binding-conflict")
            self._insert("ExecutionBinding", s.binding_uid, s.use_case_uid, source["source_uid"], None)
        else:
            require(row == (s.expected_binding_revision,), "binding-conflict")
        assignment_revision = 1 if s.import_release else s.expected_assignment_revision
        self._insert("BindingRevision", s.binding_uid, s.expected_binding_revision + 1,
                     self.stamp.change_seq, s.use_case_uid, assignment_revision, source["source_uid"],
                     release["release_uid"], dataset["dataset_uid"], dataset["manifest_hash"],
                     snapshot["snapshot_uid"], snapshot["manifest_hash"], "bind", s.expected_binding_revision)
        if s.expected_binding_revision == 0:
            self._execute("UPDATE ontology_i2.ExecutionBinding SET head_revision=? "
                          "WHERE binding_uid=? AND head_revision IS NULL", (1, s.binding_uid))
        else:
            self._execute("UPDATE ontology_i2.ExecutionBinding SET head_revision=? "
                          "WHERE binding_uid=? AND head_revision=?",
                          (s.expected_binding_revision + 1, s.binding_uid, s.expected_binding_revision))

    def _verify_records(self, group: dict, *, heads: bool) -> None:
        """Bounded readback, not merely trusting DML acknowledgements/JSON."""
        for record in group["records"]:
            if heads:
                require(self._one(
                    "SELECT source_uid,record_kind,definition_uid,evidence_kind,key_hash,identity_bytes,head_revision "
                    "FROM ontology_i2.ManagedRecord WHERE record_uid=?",
                    (record["record_uid"],),
                ) == (record["source_uid"], record["kind"], record["definition_uid"],
                      record["evidence_kind"], record["key_hash"],
                      qualified_identity(group, record), record["revision"]), "revision-conflict")
                require(self._one(
                    "SELECT MAX(revision) FROM ontology_i2.RecordRevision WHERE record_uid=?",
                    (record["record_uid"],),
                ) == (record["revision"],), "integrity-mismatch")
            require(self._one(
                "SELECT change_seq,release_uid,contract_uid,prior_revision,correction_of_revision,content_hash,record_bytes "
                "FROM ontology_i2.RecordRevision WHERE record_uid=? AND revision=?",
                (record["record_uid"], record["revision"]),
            ) == (group["change"]["change_seq"], record["release_uid"], record["contract_uid"], record["prior_revision"],
                  record["correction_of_revision"], record["content_hash"], canonical_bytes(record)),
                "integrity-mismatch")
            segments = self._fetch(
                "SELECT segment_no,segment_bytes,snapshot_uid,ingest_uid,calculation_uid FROM ontology_i2.RecordSegment "
                "WHERE record_uid=? AND revision=? ORDER BY segment_no",
                (record["record_uid"], record["revision"]), 33,
            )
            require(segments == tuple((seg["segment_no"], canonical_bytes(seg), seg["snapshot_uid"],
                                       seg["ingest_uid"], seg["calculation_uid"])
                                       for seg in record["segments"]), "integrity-mismatch")
            for segment in record["segments"]:
                prefix = (record["record_uid"], record["revision"], segment["segment_no"])
                endpoints = self._fetch(
                    "SELECT direction,entity_record_uid FROM ontology_i2.RelationshipEndpoint "
                    "WHERE record_uid=? AND revision=? AND segment_no=? ORDER BY direction",
                    prefix, 3,
                )
                require(endpoints == tuple(sorted((end["direction"], end["record_uid"])
                                                   for end in segment["endpoints"])), "integrity-mismatch")
                links = self._fetch(
                    "SELECT ordinal,input_record_uid,input_revision,input_segment_no,role "
                    "FROM ontology_i2.EvidenceLink WHERE record_uid=? AND revision=? "
                    "AND segment_no=? ORDER BY ordinal", prefix, 193,
                )
                require(links == tuple(
                    (number, link["record_uid"], link["revision"], link["segment_no"], link["role"])
                    for number, link in enumerate(segment["input_links"], 1)
                ), "integrity-mismatch")
        members = self._fetch(
            "SELECT record_uid,revision,segment_no FROM ontology_i2.DatasetMember "
            "WHERE dataset_uid=? ORDER BY record_uid,revision,segment_no",
            (group["dataset"]["dataset_uid"],), 193,
        )
        expected = tuple(sorted((record["record_uid"], record["revision"], segment["segment_no"])
                                for record in group["records"] for segment in record["segments"]))
        # SQL uniqueidentifier ordering differs from canonical UUID-string
        # ordering. Sort the bounded rows in Python, retaining duplicates and
        # overflow rows so exact membership comparison still rejects both.
        require(tuple(sorted(members)) == expected, "integrity-mismatch")
        selected = self._fetch(
            "SELECT record_uid,selected_revision FROM ontology_i2.DatasetRecord "
            "WHERE dataset_uid=? ORDER BY record_uid", (group["dataset"]["dataset_uid"],), 7,
        )
        require(tuple(sorted(selected)) == tuple(sorted((record["record_uid"], record["revision"])
                                                        for record in group["records"])),
                "integrity-mismatch")

    def stage(self, state: HistoryState, committed_group: bytes) -> None:
        require(self.state is not None and not self.staged and self.audit_bytes == committed_group,
                "transaction-state-invalid")
        require(state.groups == (*self.state.groups, committed_group)
                and state.gaps == self.state.gaps
                and state.history_completeness == self.state.history_completeness,
                "integrity-mismatch")
        validate_history(state, self.d.validator)
        require(sum(map(len, state.groups)) <= MAX_HISTORY_BYTES, "capacity-unavailable")
        group = self.d.validator.validate(committed_group)
        self._admit(committed_group)
        if self.repository.selection.import_release:
            self._import_release(group)
        else:
            self._check_release(group)
            require(bool(self.state.groups), "contract-unsupported")
        self._stage_dataset(group)
        self._stage_records(group)
        self._stage_binding(group)
        self._insert("GroupHistory", group["group_uid"], self.stamp.change_seq, FORMAT, committed_group)
        if not self.state.groups:
            self._insert("HistoryStatus", group["group_uid"], state.history_completeness,
                         canonical_bytes({"gaps": [dict(gap.__dict__) for gap in state.gaps]}))
        self._check_release(group)
        self._verify_records(group, heads=True)
        # Verify ALL newly bootstrapped heads, including assignment and binding.
        self._verify_new_selection(group)
        control = self._one("SELECT store_generation,last_change FROM ontology_i2.StoreState WHERE singleton=1")
        require(control == (state.store_generation, state.committed_checkpoint), "checkpoint-conflict")
        receipt = self._receipt(group)
        self._insert("MutationReceipt", self.repository.command.request_id, state.store_generation,
                     self.repository.operation_hash, canonical_bytes(receipt), digest(receipt))
        self.staged = True

    def _verify_new_selection(self, group: dict) -> None:
        # Reuse the same full predicate with the new independent counters; do
        # not mutate the caller's frozen expected-head contract.
        from dataclasses import replace

        old = self.repository.selection
        new = replace(old, expected_assignment_revision=1 if old.import_release else old.expected_assignment_revision,
                      expected_binding_revision=old.expected_binding_revision + 1, import_release=False)
        self.repository.selection = new
        try:
            self._check_dependencies(group, current=True)
        finally:
            self.repository.selection = old

    def _receipt(self, group: dict) -> dict:
        s = self.repository.selection
        return {
            "domain": "ontology-i2-mutation-receipt-v1",
            "request_id": self.repository.command.request_id,
            "sql_request_hash": self.repository.operation_hash,
            "store_generation": group["change"]["store_generation"],
            "recorded_checkpoint": group["change"]["change_seq"],
            "change_hash": group["change"]["change_hash"],
            "audit_hash": self.audit_hash,
            "revisions": sorted([[record["record_uid"], record["revision"]] for record in group["records"]]),
            "catalog_revision": s.expected_catalog_revision,
            "assignment_revision": 1 if s.import_release else s.expected_assignment_revision,
            "binding_revision": s.expected_binding_revision + 1,
            "dataset_uid": group["dataset"]["dataset_uid"],
            "dataset_manifest_hash": group["dataset"]["manifest_hash"],
            "snapshot_uid": group["snapshot"]["snapshot_uid"],
            "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
            "origin": "mock-import", "inspection_only": True,
        }

    def commit(self) -> str:
        require(self.staged and self.audit_bytes is not None and not self.commit_attempted,
                "transaction-state-invalid")
        group = decode_json(self.audit_bytes)
        generation = group["change"]["store_generation"]
        try:
            self._admit(self.audit_bytes)
            self._fence_check(generation)
            intent_document = {
                "domain": "ontology-i2-authority-intent-v1",
                "request_hash": self.repository.operation_hash,
                "change_hash": group["change"]["change_hash"],
                "receipt_hash": digest(self._receipt(group)),
                "audit_hash": self.audit_hash,
                "store_generation": generation, "checkpoint": group["change"]["change_seq"],
                "selection": self.repository.selection.document(), "group": group,
                "authority_actions": (
                    ["mock-release-import", "first-assignment", "dataset-seal", "bind"]
                    if self.repository.selection.import_release else ["dataset-seal", "rebind"]
                ),
            }
            self.ticket = self.d.fence.prepare(
                generation, group["change"]["request_id"],
                canonical_bytes(intent_document), digest(intent_document),
            )
            require(type(self.ticket) is str and 0 < len(self.ticket) <= 256, "authority-unavailable")
        except Exception:
            # prepare might have durably written even when acknowledgement was
            # lost. The independent coordinator must remain fenced/reconcile.
            raise OperationalError("authority-unavailable") from None
        self.commit_attempted = True
        try:
            require(self._session().commit() is True, "commit-outcome-unknown")
            self.committed = True
            require(self.d.fence.acknowledge(self.ticket, group["change"]["change_hash"]) is True,
                    "commit-outcome-unknown")
            require(self.d.fence.check(generation) is True, "commit-outcome-unknown")
            self._admit(self.audit_bytes)
        except Exception:
            raise OperationalError("commit-outcome-unknown") from None
        return group["change"]["change_hash"]


def append_group(command: GroupCommand, *, selection: Selection,
                 dependencies: SqlDependencies) -> MutationResult:
    """No implicit receipt replay. On UNKNOWN reconcile same-generation receipt."""
    try:
        repository = SqlGroupRepository(command, selection=selection, dependencies=dependencies)
        return apply_group(command, validator=dependencies.validator,
                           repository=repository, audit=SqlGroupAudit())
    except OperationalError as error:
        raise _safe_error(error) from None
    except Exception:
        raise OperationalError("storage-unavailable") from None


@dataclass(frozen=True)
class _ReadCommand:
    expected_store_generation: str
    actor_ref: str


@dataclass
class _ReadRepository:
    """Private transaction context; never a fabricated GroupCommand."""

    command: _ReadCommand
    selection: Selection
    dependencies: SqlDependencies
    proposal: dict
    operation_hash: str
    operation: str


class SqlHistoryRepository:
    """Current-admitted inspection ONLY, no executable resolver or token API.

    Both APIs take explicit generation. inspect requires a recorded checkpoint
    and effective instant, never latest/time-only selection. Every dependency
    and payload is loaded within the same serialized snapshot. Retired targets
    require current explicit history admission; current withdrawal always denies
    disclosure. Inspection never constitutes execution permission. Missing
    receipts are UNKNOWN, not evidence of rollback. No method blindly resubmits
    a command.
    """

    def __init__(self, *, dependencies: SqlDependencies):
        self.d = dependencies

    def _transaction(self, *, generation: str, actor_ref: str,
                     selection: Selection, group_uid: str, operation: str,
                     selector: dict) -> SqlGroupTransaction:
        import re
        from operational_history import _uuid

        _uuid(generation)
        _uuid(group_uid)
        require(type(actor_ref) is str and
                re.fullmatch(r"[a-z][a-z0-9-]{0,127}", actor_ref) is not None)
        operation_hash = digest({
            "domain": "ontology-i2-inspection-v1", "operation": operation,
            "generation": generation, "actor_ref": actor_ref, "group_uid": group_uid,
            "selection": selection.document(), "selector": selector,
        })
        context = _ReadRepository(
            _ReadCommand(generation, actor_ref), selection, self.d,
            {"group_uid": group_uid}, operation_hash, operation,
        )
        return SqlGroupTransaction(context)

    def inspect(
        self, *, store_generation: str, actor_ref: str, selection: Selection,
        group_uid: str, checkpoint: int, effective_at: str, record_uid: str,
        dataset_uid: str | None = None, dataset_manifest_hash: str | None = None,
    ) -> Inspection:
        """Bounded 64 groups / 8 MiB total; no truncation or synthesized gaps."""
        try:
            selector = {
                "checkpoint": checkpoint, "effective_at": effective_at,
                "record_uid": record_uid, "dataset_uid": dataset_uid,
                "dataset_manifest_hash": dataset_manifest_hash,
            }
            from operational_history import _counter, _uuid
            from operational_records import instant

            _counter(checkpoint)
            _uuid(record_uid)
            instant(effective_at)
            tx = self._transaction(
                generation=store_generation, actor_ref=actor_ref, selection=selection,
                group_uid=group_uid, operation="inspect-direct-dependency", selector=selector,
            )
            with tx:
                generation, frontier = tx._control()
                require(checkpoint <= frontier, "checkpoint-conflict")
                state = tx._history(generation, frontier)
                groups = validate_history(state, self.d.validator)
                # Check that a missing committed tail is not silently described
                # as complete by comparing immutable identities/current heads.
                if groups:
                    tx._verify_records(groups[-1], heads=True)
                tx._check_inspection_selection(groups, checkpoint=checkpoint)
                selected = [group for group in groups if group["change"]["change_seq"] <= checkpoint]
                if dataset_uid is not None:
                    selected = [group for group in selected
                                if group["dataset"]["dataset_uid"] == dataset_uid
                                and group["dataset"]["manifest_hash"] == dataset_manifest_hash]
                if selected:
                    group = selected[-1]
                    tx._check_dependencies(group, current=False, inspection=True)
                    tx._verify_records(group, heads=False)
                    tx._admit(canonical_bytes(group))
                    state_row = tx._one(
                        "SELECT TOP (1) status FROM ontology_i2.DatasetState "
                        "WHERE dataset_uid=? AND change_seq<=? ORDER BY revision DESC",
                        (group["dataset"]["dataset_uid"], checkpoint),
                    )
                    require(state_row == ("sealed",), "history-unavailable")
                result = inspect_record(
                    state, validator=self.d.validator, store_generation=generation,
                    checkpoint=checkpoint, effective_at=effective_at, record_uid=record_uid,
                    dataset_uid=dataset_uid, dataset_manifest_hash=dataset_manifest_hash,
                )
                tx._fence_check(generation)
                tx._admit(canonical_bytes(selected[-1]) if selected else None)
                tx._check_inspection_selection(groups, checkpoint=checkpoint)
                if selected:
                    tx._check_dependencies(selected[-1], current=False, inspection=True)
            return result
        except OperationalError as error:
            raise _safe_error(error) from None
        except Exception:
            raise OperationalError("history-unavailable") from None

    def lookup_receipt(
        self, command: GroupCommand, *, selection: Selection,
    ) -> bytes | None:
        """Exact subject/input/current-generation only. None means UNKNOWN.

        Returns immutable minimal safe receipt bytes, never mutation success or
        execution authority. No historical-generation receipt reinterpretation.
        Current admission and independent fence are mandatory even on not-found.
        """
        try:
            proposal = decode_json(command.proposal)
            expected_hash = sql_request_hash(command, selection)
            tx = self._transaction(
                generation=command.expected_store_generation, actor_ref=command.actor_ref,
                selection=selection, group_uid=proposal["group_uid"],
                operation="lookup-direct-dependency-receipt",
                selector={"request_id": command.request_id, "sql_request_hash": expected_hash},
            )
            with tx:
                generation, checkpoint = tx._control()
                row = tx._one(
                    "SELECT store_generation,request_hash,receipt_bytes,receipt_hash "
                    "FROM ontology_i2.MutationReceipt WHERE request_id=?", (command.request_id,),
                )
                encoded = None
                if row is not None:
                    require(len(row) == 4 and row[:2] == (generation, expected_hash),
                            "request-id-conflict")
                    encoded = row[2]
                    doc = decode_json(encoded)
                    require(encoded == canonical_bytes(doc) and row[3] == digest(doc),
                            "integrity-mismatch")
                    require(doc["store_generation"] == generation
                            and doc["sql_request_hash"] == expected_hash
                            and doc["request_id"] == command.request_id
                            and doc["origin"] == "mock-import"
                            and doc["inspection_only"] is True
                            and type(doc["recorded_checkpoint"]) is int
                            and 0 < doc["recorded_checkpoint"] <= checkpoint, "integrity-mismatch")
                    # The immutable journal must corroborate receipt contents,
                    # including actor/input. Restored/not-found is never rollback.
                    audit = tx._one(
                        "SELECT change_seq,store_generation,actor_ref,request_hash,change_hash,"
                        "previous_audit_hash,audit_hash,envelope "
                        "FROM ontology_i2.ChangeSet WHERE request_id=?", (command.request_id,),
                    )
                    require(audit is not None and len(audit) == 8 and audit[:5] == (
                        doc["recorded_checkpoint"], generation, command.actor_ref,
                        expected_hash, doc["change_hash"],
                    ), "integrity-mismatch")
                    envelope = decode_json(audit[7])
                    require(canonical_bytes(envelope) == audit[7]
                            and canonical_bytes(envelope["selection"]) == canonical_bytes(selection.document())
                            and envelope["sql_request_hash"] == expected_hash
                            and envelope["previous_audit_hash"] == audit[5]
                            and doc["audit_hash"] == audit[6] == digest(envelope), "integrity-mismatch")
                    group = self.d.validator.validate(canonical_bytes(envelope["group"]))
                    require(tx._one(
                        "SELECT namespace_uid FROM ontology_i2.ChangeSet WHERE request_id=?",
                        (command.request_id,),
                    ) == (selection.namespace_uid,), "integrity-mismatch")
                    require(canonical_bytes({k: v for k, v in group.items() if k != "change"})
                            == canonical_bytes(proposal), "request-id-conflict")
                    require(group["change"]["request_id"] == command.request_id
                            and group["change"]["actor_ref"] == command.actor_ref
                            and group["change"]["change_hash"] == doc["change_hash"],
                            "integrity-mismatch")
                    # Compare all receipt fields, not just its unkeyed digest.
                    original = tx.repository
                    tx.audit_hash = audit[6]
                    tx.repository = SqlGroupRepository(command, selection=selection, dependencies=self.d)
                    try:
                        require(canonical_bytes(doc) == canonical_bytes(tx._receipt(group)), "integrity-mismatch")
                    finally:
                        tx.repository = original
                    tx._check_dependencies(group, current=False, inspection=True)
                    tx._admit(canonical_bytes(group))
                tx._fence_check(generation)
                tx._admit(canonical_bytes(proposal))
                if row is not None:
                    # Preserve original-request receipt semantics (including
                    # original expected heads), but never disclose a receipt
                    # for a dataset that is currently withdrawn.
                    tx._check_dependencies(group, current=False, inspection=True)
            return encoded
        except OperationalError as error:
            raise _safe_error(error) from None
        except Exception:
            raise OperationalError("receipt-unavailable") from None
