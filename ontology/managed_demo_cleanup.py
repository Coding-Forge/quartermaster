"""Offline-authored exact-seven Demo cleanup plan/preflight/SQL renderer.

Ordering: separately qualify/perform 0007 first, retain/restore-check Demo
definitions AND rows, retire all consumers, quiesce writers, capture fresh
identity/schema/dependencies/bytes, prepare/review 0008, then (only with separately
authenticated operator approval) execute rendered SQL before first initialization.
Re-capture initialization's schema and absent-Demo baselines afterward.
Populated managed stores, partial cleanup and retries are not supported.

No driver, CLI, startup hook, HTTP route, authenticated approval implementation
or archive writer is supplied here. Missing qualified external approval denies
rendering. A successful render returns usable parameterized SQL with a guarded
COMMIT; the approved operator executes artifact.sql with artifact.parameters,
unchanged, in one batch/session with no ambient transaction and no automatic
retry. SQL reference checks are NOT authentication: only the trusted external
verifier can authenticate approval of the exact plan, observation and rendered
SQL. No live approval is supplied by this source or by offline tests.

Platform transaction/DDL support and external verifier/archive/maintenance
qualification remain prerequisites. Hashes/references alone do not prove
recoverability, actual target identity, metadata visibility or consumer retirement.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
from pathlib import Path
from typing import Annotated, Callable, Literal

from pydantic import Field, StringConstraints, model_validator

from managed_canonical import canonical, require
from managed_contracts import Hash, Strict
from managed_initialization import PreservedTableBaseline
from managed_schema import (
    CORE_TABLES, DEMO_TABLES, DEPENDENCY_VALUE, PROTECTED_TABLES,
    V3_EMPTY_GUARD_SQL, V3_INVENTORY_VALUE, inventory_value,
)

FORMAT = "ontology-managed-demo-cleanup-v1"
MAX_PLAN_BYTES = 65536
MAX_SQL_BYTES = 1048576
MAX_AGE = timedelta(minutes=5)
REFERENCE = Annotated[str, StringConstraints(min_length=1, max_length=512, pattern=r"\S")]
# Historical observation only, never a default or an approval requirement.
# Expected counts come exclusively from each explicitly approved plan's
# preserved_tables baselines (bounded to 4096 rows per table by that contract).
COUNTS = dict(zip(DEMO_TABLES, (6, 1, 2, 1, 0, 0, 1), strict=True))
# (constraint, parent, target); column mappings/definitions are additionally
# bound by the independently captured full schema/dependency fingerprints.
FOREIGN_KEYS = (
    ("FK_DemoCatalog_Receipt", "DemoCatalog", "DemoImportReceipt"),
    ("FK_DemoImportReceipt_Extension", "DemoImportReceipt", "DemoExtension"),
    ("FK_DemoPublicationEvent_Extension", "DemoPublicationEvent", "DemoPublicationExtension"),
    ("FK_DemoPublishedCatalog_Extension", "DemoPublishedCatalog", "DemoPublicationExtension"),
    ("FK_DemoPublishedCatalog_Publication", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoPublishedCatalog_Review", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoPublishedCatalog_Validation", "DemoPublishedCatalog", "DemoPublicationEvent"),
    ("FK_DemoRecord_Catalog", "DemoRecord", "DemoCatalog"),
    ("FK_DemoRecord_Receipt", "DemoRecord", "DemoImportReceipt"),
)
TRIGGERS = (
    ("TR_DemoPublicationExtension_AppendOnly", "DemoPublicationExtension"),
    ("TR_DemoPublicationEvent_AppendOnly", "DemoPublicationEvent"),
    ("TR_DemoPublishedCatalog_AppendOnly", "DemoPublishedCatalog"),
)
APPROVAL_PURPOSES = (
    "exact-seven-removal", "recovery-restored-and-durable",
    "external-and-dynamic-consumers-retired", "exclusive-maintenance",
    "complete-metadata-and-exact-target", "protected-source-catalog-bytes",
)

# UTF-8 SQL JSON, not the Python canonical codec. The identity is deliberately
# opaque to this library: ontology_i2 is a schema, NEVER a database identity.
TARGET_VALUE = """(SELECT CONVERT(nvarchar(128),SERVERPROPERTY('ServerName')) AS server_name,
 DB_NAME() AS database_name,DB_ID() AS database_id
 FOR JSON PATH,WITHOUT_ARRAY_WRAPPER,INCLUDE_NULL_VALUES)"""
DEPENDENCIES_VALUE = """(SELECT JSON_QUERY(""" + DEPENDENCY_VALUE + """) AS dependencies,
 JSON_QUERY((SELECT SCHEMA_NAME(schema_id) AS schema_name,name,base_object_name
 FROM sys.synonyms ORDER BY schema_id,name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS synonyms FOR JSON PATH,WITHOUT_ARRAY_WRAPPER)"""
# Keep detailed columns/FKs/checks/indexes, but remove database-wide components
# which necessarily change when the three Demo triggers disappear.
RETAINED_VALUE = inventory_value(CORE_TABLES + PROTECTED_TABLES, complete=True)
for _section in ("triggers", "modules", "permissions", "dependencies"):
    RETAINED_VALUE = "JSON_MODIFY(" + RETAINED_VALUE + ",'$." + _section + "',NULL)"
RETAINED_VALUE = """(SELECT JSON_QUERY(""" + RETAINED_VALUE + """) AS tables,
 JSON_QUERY((SELECT t.name AS table_name,tr.name,tr.is_disabled,tr.is_instead_of_trigger,m.definition
 FROM sys.tables t JOIN sys.triggers tr ON tr.parent_id=t.object_id
 LEFT JOIN sys.sql_modules m ON m.object_id=tr.object_id
 WHERE t.schema_id=SCHEMA_ID('ontology_i2') AND t.name IN("""
RETAINED_VALUE += ",".join("'" + n + "'" for n in CORE_TABLES + PROTECTED_TABLES)
RETAINED_VALUE += """) ORDER BY t.name COLLATE Latin1_General_100_BIN2,tr.name COLLATE Latin1_General_100_BIN2
 FOR JSON PATH,INCLUDE_NULL_VALUES)) AS triggers FOR JSON PATH,WITHOUT_ARRAY_WRAPPER)"""


class RecoveryEvidence(Strict):
    """Hashes of retained external archives, not archives or proof of recovery.

    Definitions must include columns, data types, identity/computed/defaults,
    keys, FKs, checks, indexes, triggers, permissions and restore ordering.
    Rows must be losslessly recoverable, including binary/text/null fidelity.
    The external verifier must authenticate custody and successful restoration.
    """

    definitions_archive_sha256: Hash
    rows_archive_sha256: Hash
    restored_evidence_sha256: Hash
    custody_reference: REFERENCE


class DemoCleanupPlan(Strict):
    format: Literal["ontology-managed-demo-cleanup-v1"]
    schema_name: Literal["ontology_i2"]
    sequencing: Literal["after-0007-before-first-initialization"]
    target_identity_sha256: Hash
    captured_at: datetime
    valid_until: datetime
    before_schema_sha256: Hash
    after_schema_sha256: Hash
    before_dependency_sha256: Hash
    after_dependency_sha256: Hash
    retained_definition_sha256: Hash
    preserved_tables: dict[str, PreservedTableBaseline]
    recovery: dict[str, RecoveryEvidence]
    approval_references: dict[str, REFERENCE]

    @model_validator(mode="after")
    def bounded_exact_plan(self):
        require(_utc(self.captured_at) and _utc(self.valid_until)
                and timedelta(0) < self.valid_until - self.captured_at <= MAX_AGE,
                "demo-cleanup-freshness-invalid")
        require(set(self.preserved_tables) == set(PROTECTED_TABLES + DEMO_TABLES)
                and all(b.present for b in self.preserved_tables.values()),
                "demo-cleanup-baseline-invalid")
        # Changed counts require a NEW explicit baseline, fresh matching
        # observation, recoverable rows and exact plan/SQL approval. Never
        # replace these baselines with observed counts during preflight/render.
        require(set(self.recovery) == set(DEMO_TABLES)
                and set(self.approval_references) == set(APPROVAL_PURPOSES),
                "demo-cleanup-evidence-incomplete")
        require(self.before_schema_sha256 != self.after_schema_sha256
                and self.before_dependency_sha256 != self.after_dependency_sha256,
                "demo-cleanup-transition-invalid")
        canonical(self.model_dump(mode="json"), MAX_PLAN_BYTES)
        return self


class DemoCleanupObservation(Strict):
    """Independent fresh trusted capture, never browser/request assertions.

    Collector must have full database metadata visibility and prove the exact
    tables, nine FK bindings, three trigger bindings, no other Demo dependencies,
    all 23 core tables empty, constraints trusted/enabled and no active writers.
    Demo-owned CHECK expression dependencies are permitted only when every
    referenced object resolves inside the seven; fingerprints bind them too.
    Row counts/bytes/hashes must match this plan, not historical COUNTS.
    Dynamic/external consumers cannot be disproved from sys catalog captures;
    their retirement needs separate authenticated evidence.
    """

    captured_at: datetime
    target_identity_sha256: Hash
    schema_name: Literal["ontology_i2"]
    schema_sha256: Hash
    dependency_sha256: Hash
    retained_definition_sha256: Hash
    preserved_tables: dict[str, PreservedTableBaseline]
    tables: tuple[str, ...] = Field(min_length=32, max_length=32)
    foreign_keys: tuple[tuple[str, str, str], ...] = Field(min_length=9, max_length=9)
    triggers: tuple[tuple[str, str], ...] = Field(min_length=3, max_length=3)
    core_empty: Literal[True]
    constraints_trusted: Literal[True]
    complete_metadata: Literal[True]
    maintenance_exclusive: Literal[True]
    unexpected_demo_dependencies: tuple[str, ...] = Field(max_length=0)


@dataclass(frozen=True)
class DemoCleanupPreflight:
    plan_sha256: str
    observation_sha256: str
    template_sha256: str
    sql_sha256: str
    approval_verified: Literal[True] = True


@dataclass(frozen=True)
class DemoCleanupArtifact:
    sql: str
    sql_sha256: str
    parameters: tuple[str, ...]
    preflight: DemoCleanupPreflight
    execution_mode: Literal["manual-operator-only"] = "manual-operator-only"


# Must be supplied by trusted composition, not deserialized from a request.
# Arguments are canonical binding bytes, opaque authenticated envelope and UTC
# now. True means ALL APPROVAL_PURPOSES have independently verified authority
# for manual operator execution of the EXACT binding, actual target, time
# window, archives, observed rows and rendered SQL. It must also confirm the
# separate 0007 approval/completion; this approval cannot authorize those eight
# retirements. A reference-string/presence-only verifier is explicitly invalid.
# Mock verifiers are test-only and cannot approve operator execution.
# This module implements no verifier and supplies no live approval.
ApprovalVerifier = Callable[[bytes, bytes, datetime], bool]


def _utc(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() == timedelta(0)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _template() -> str:
    template = (Path(__file__).parent / "migrations/0008_managed_remove_demo.sql").read_text(
        encoding="utf-8"
    )
    require(len(template.encode("utf-8")) <= MAX_SQL_BYTES, "demo-cleanup-artifact-invalid")
    return template


def _render_sql(template: str) -> str:
    """Source-owned substitutions only; no plan content is executable SQL."""
    replacements = {
        "__EMPTY_GUARD__": V3_EMPTY_GUARD_SQL,
        "__SCHEMA_VALUE__": V3_INVENTORY_VALUE,
        "__DEPENDENCY_VALUE__": DEPENDENCIES_VALUE,
        "__TARGET_VALUE__": TARGET_VALUE,
        "__RETAINED_VALUE__": RETAINED_VALUE,
    }
    for marker, source in replacements.items():
        require(template.count(marker) == 1, "demo-cleanup-artifact-invalid")
        template = template.replace(marker, source.replace("'", "''"))
    require("__" not in template and len(template.encode("utf-8")) <= MAX_SQL_BYTES,
            "demo-cleanup-artifact-invalid")
    return template


def plan_demo_cleanup(*, descriptor: dict) -> DemoCleanupPlan:
    """Validate typed preparation (including UTC datetimes), never authorize.

    The validated JSON projection is bounded by the plan validator. JSON callers
    must explicitly parse their datetimes first; strict models do not coerce
    untrusted timestamp strings through this Python interface.
    """
    return DemoCleanupPlan.model_validate(descriptor)


def preflight_demo_cleanup(
    *, plan: DemoCleanupPlan, observation: DemoCleanupObservation,
    approved_plan_sha256: str, now: datetime,
    approval_envelope: bytes = b"", verify_approval: ApprovalVerifier | None = None,
) -> DemoCleanupPreflight:
    """Require authenticated exact operator approval; perform no SQL operations.

    The verifier must be independently qualified for the operator environment.
    Local mock acceptance is not live approval and must never be substituted.
    """
    # Frozen Pydantic models can contain mutable dictionaries: snapshot/revalidate.
    plan = DemoCleanupPlan.model_validate(plan.model_dump())
    observation = DemoCleanupObservation.model_validate(observation.model_dump())
    raw = canonical(plan.model_dump(mode="json"), MAX_PLAN_BYTES)
    require(_sha(raw) == approved_plan_sha256, "demo-cleanup-plan-approval-mismatch", 403)
    require(_utc(now) and _utc(observation.captured_at)
            and plan.captured_at == observation.captured_at
            and plan.captured_at <= now < plan.valid_until,
            "demo-cleanup-capture-stale", 403)
    require(observation.target_identity_sha256 == plan.target_identity_sha256
            and observation.schema_sha256 == plan.before_schema_sha256
            and observation.dependency_sha256 == plan.before_dependency_sha256
            and observation.retained_definition_sha256 == plan.retained_definition_sha256
            and observation.preserved_tables == plan.preserved_tables,
            "demo-cleanup-observation-mismatch")
    require(set(observation.tables) == set(CORE_TABLES + PROTECTED_TABLES + DEMO_TABLES)
            and set(observation.foreign_keys) == set(FOREIGN_KEYS)
            and set(observation.triggers) == set(TRIGGERS),
            "demo-cleanup-unexpected-dependencies")
    observed_raw = canonical(observation.model_dump(mode="json"), MAX_PLAN_BYTES)
    template = _template()
    template_sha = _sha(template.encode("utf-8"))
    sql_sha = _sha(_render_sql(template).encode("utf-8"))
    binding = canonical({
        "format": FORMAT, "plan_sha256": _sha(raw),
        "observation_sha256": _sha(observed_raw), "template_sha256": template_sha,
        "sql_sha256": sql_sha,
        "purposes": list(APPROVAL_PURPOSES), "scope": "operator-exact-seven-cleanup",
    }, MAX_PLAN_BYTES)
    require(verify_approval is not None and type(approval_envelope) is bytes
            and 0 < len(approval_envelope) <= MAX_PLAN_BYTES,
            "demo-cleanup-authenticated-evidence-required", 403)
    require(verify_approval(binding, approval_envelope, now) is True,
            "demo-cleanup-authenticated-evidence-denied", 403)
    return DemoCleanupPreflight(_sha(raw), _sha(observed_raw), template_sha, sql_sha)


def render_demo_cleanup(
    *, plan: DemoCleanupPlan, observation: DemoCleanupObservation,
    approved_plan_sha256: str, now: datetime,
    approval_envelope: bytes = b"", verify_approval: ApprovalVerifier | None = None,
) -> DemoCleanupArtifact:
    """Return executable guarded SQL only after qualified external approval.

    For a separately approved manual execution, bind artifact.parameters to
    artifact.sql without modification. Success commits the exact seven drops
    only after retained/protected reconciliation. Failures roll back; lost
    outcomes require independent reconciliation, never an automatic retry.
    This function itself never opens a connection or executes SQL.
    """
    plan = DemoCleanupPlan.model_validate(plan.model_dump())
    observation = DemoCleanupObservation.model_validate(observation.model_dump())
    preflight = preflight_demo_cleanup(
        plan=plan, observation=observation, approved_plan_sha256=approved_plan_sha256,
        now=now, approval_envelope=approval_envelope, verify_approval=verify_approval,
    )
    template = _template()
    require(_sha(template.encode("utf-8")) == preflight.template_sha256,
            "demo-cleanup-template-changed")
    sql = _render_sql(template)
    require(_sha(sql.encode("utf-8")) == preflight.sql_sha256,
            "demo-cleanup-rendered-sql-changed")
    raw = canonical(plan.model_dump(mode="json"), MAX_PLAN_BYTES)
    require(_sha(raw) == preflight.plan_sha256, "demo-cleanup-plan-changed")
    return DemoCleanupArtifact(
        sql, preflight.sql_sha256, (raw.decode("utf-8"),), preflight,
    )
