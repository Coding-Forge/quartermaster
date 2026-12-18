"""Pure bounded rendering of the approved EMPTY v2 -> v3 transition.

No connection, installation, execution, startup upgrade or generation adoption.
The caller supplies an independently retained approval-manifest SHA, never a
digest obtained from the proposed descriptor. Rendered SQL and its SHA must be
independently validated/approved before any separately authorized maintenance.
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from managed_canonical import canonical, require
from managed_contracts import Hash, Strict
from managed_initialization import PreservedTableBaseline
from managed_schema import (
    CORE_TABLES, DEMO_TABLES, DEPENDENCY_VALUE, PRESERVED_GUARD_SQL, PROTECTED_TABLES,
    RETIRED_TABLES, V2_INVENTORY_VALUE, V3_EMPTY_GUARD_SQL, V3_INVENTORY_VALUE,
)

ROUTINES = ("ManagedSaveDraftCore", "ManagedImportDatasetCore", "ManagedInitializeImportCore")


class RetirementDescriptor(Strict):
    format: Literal["ontology-managed-retirement-v1"]
    transition: Literal["ontology-managed-records-2->ontology-managed-records-3"]
    approved_target_reference: str
    maintenance_approval_reference: str
    recovery_approval_reference: str
    external_consumer_retirement_reference: str
    protected_byte_evidence_reference: str
    v2_schema_sha256: Hash
    v2_dependency_sha256: Hash
    v3_schema_sha256: Hash
    v2_module_sha256: dict[str, Hash]
    v3_module_sha256: dict[str, Hash]
    preserved_tables: dict[str, PreservedTableBaseline]

    @model_validator(mode="after")
    def closed_plan(self):
        require(all(bool(getattr(self, name)) for name in (
            "approved_target_reference", "maintenance_approval_reference", "recovery_approval_reference",
            "external_consumer_retirement_reference", "protected_byte_evidence_reference",
        )), "retirement-approval-required", 403)
        require(set(self.v2_module_sha256) == set(ROUTINES)
                and set(self.v3_module_sha256) == set(ROUTINES + ("ManagedAssertV3EmptyCore",))
                and set(self.preserved_tables) == set(PROTECTED_TABLES + DEMO_TABLES)
                and all(self.preserved_tables[n].present for n in PROTECTED_TABLES),
                "retirement-plan-invalid")
        return self


@dataclass(frozen=True)
class RetirementArtifact:
    sql: str
    sql_sha256: str
    parameters: tuple[str]
    descriptor_sha256: str


def render_retirement(*, descriptor: RetirementDescriptor, approved_descriptor_sha256: str):
    raw = canonical(descriptor.model_dump(mode="json"), 65536)
    require(hashlib.sha256(raw).hexdigest() == approved_descriptor_sha256,
            "retirement-approval-mismatch", 403)
    filename = Path(__file__).parent / "migrations/0007_managed_retire_unused.sql"
    template = filename.read_text(encoding="utf-8")
    require(len(template.encode("utf-8")) <= 1048576, "retirement-artifact-invalid")
    helper = (
        "CREATE OR ALTER PROCEDURE ontology_i2.ManagedAssertV3EmptyCore "
        "@initial nvarchar(max) AS BEGIN SET NOCOUNT ON; SET XACT_ABORT ON;\n"
        + V3_EMPTY_GUARD_SQL + "\nEND;"
    )
    replacements = {
        "__V2_INVENTORY__": V2_INVENTORY_VALUE,
        "__V3_INVENTORY__": V3_INVENTORY_VALUE,
        "__DEPENDENCY_INVENTORY__": DEPENDENCY_VALUE,
        "__V3_GUARD_PROCEDURE__": helper,
        "__PRESERVED_GUARD__": PRESERVED_GUARD_SQL,
    }
    for marker, source_owned in replacements.items():
        require(template.count(marker) == 1, "retirement-artifact-invalid")
        template = template.replace(marker, source_owned.replace("'", "''"))
    require("__V" not in template and "__PRESERVED_" not in template
            and "__DEPENDENCY_" not in template and len(template.encode("utf-8")) <= 1048576,
            "retirement-artifact-invalid")
    return RetirementArtifact(
        sql=template, sql_sha256=hashlib.sha256(template.encode("utf-8")).hexdigest(),
        parameters=(raw.decode("utf-8"),),
        descriptor_sha256=approved_descriptor_sha256,
    )
