"""Offline evidence checks for a future metadata import, not a writer.

The approved intent validator remains the capture and lineage parser. Passing
these additional checks does not establish source identity, semantic mapping,
target integrity, authority, or permission to perform any live operation.
"""

from __future__ import annotations

from dataclasses import dataclass

try:
    from source_catalog import LAKEHOUSE_SOURCE, object_ref
    from source_catalog_import_intent import (
        ImportIntent,
        REQUIRED_CANDIDATE_REFS,
        prepare_import_intent,
    )
except ModuleNotFoundError as exc:
    if exc.name not in {"source_catalog", "source_catalog_import_intent"}:
        raise
    from .source_catalog import LAKEHOUSE_SOURCE, object_ref
    from .source_catalog_import_intent import (
        ImportIntent,
        REQUIRED_CANDIDATE_REFS,
        prepare_import_intent,
    )


class ImportReadinessError(ValueError):
    """Fixed-code failure without source metadata or exception text."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _ref(name: str) -> str:
    return object_ref(LAKEHOUSE_SOURCE, "dbo", name)


_LINK_NAMES = (
    ("qm_gold_supplier_risk_evidence", (
        "qm_silver_part", "qm_silver_bom", "qm_silver_purchase_order",
    )),
    ("qm_gold_material_readiness_evidence", (
        "qm_silver_program", "qm_silver_part", "qm_silver_bom",
        "qm_silver_purchase_order", "qm_silver_inventory_balance",
        "qm_silver_schedule_buffer", "qm_silver_program_demand",
        "qm_silver_inventory_allocation", "qm_silver_po_allocation",
    )),
    ("qm_gold_obsolescence_evidence", ("qm_silver_part", "qm_silver_bom")),
)
_LINKS = frozenset(
    (_ref(source), _ref(target))
    for target, sources in _LINK_NAMES
    for source in sources
)
_PINNED_OBJECTS = frozenset(source for source, _ in _LINKS)


@dataclass(frozen=True)
class OfflineEvidence:
    """Validated candidate only; the canonical intent is not a commit receipt."""

    intent: ImportIntent


def prepare_offline_evidence(
    capture_documents: tuple[bytes, ...],
    lineage_evidence_document: bytes,
) -> OfflineEvidence:
    """Require complete admitted source evidence and the exact pinned links.

    This performs no I/O. It deliberately adds stricter checks to the candidate
    contract, which can represent unresolved inventory and partial lineage.
    """
    intent = prepare_import_intent(capture_documents, lineage_evidence_document)
    document = intent.document
    links = document["lineage"]
    actual_links = {
        (link["source_object_ref"], link["output_object_ref"])
        for link in links
    }
    if len(links) != 14 or actual_links != _LINKS:
        raise ImportReadinessError("PINNED_LINEAGE_INCOMPLETE")

    objects = {item["object_ref"]: item for item in document["candidate_objects"]}
    required = REQUIRED_CANDIDATE_REFS | _PINNED_OBJECTS
    if any(
        ref not in objects or objects[ref]["admission"] != "admitted"
        for ref in required
    ):
        raise ImportReadinessError("SOURCE_INVENTORY_INCOMPLETE")

    admitted = {
        ref: obj for ref, obj in objects.items() if obj["admission"] == "admitted"
    }
    if any(
        ref not in _PINNED_OBJECTS
        for ref, obj in admitted.items()
        if obj["layer"] == "silver"
    ):
        raise ImportReadinessError("UNPINNED_SILVER_CANDIDATE_ADMITTED")
    for obj in admitted.values():
        if obj["completeness"] != "complete" or any(
            obj[name] != "complete"
            for name in (
                "primary_key_capture_state",
                "unique_key_capture_state",
                "foreign_key_capture_state",
            )
        ):
            raise ImportReadinessError("SOURCE_KEY_INVENTORY_INCOMPLETE")
        for key in (*obj["primary_keys"], *obj["unique_keys"]):
            if (
                key["declaration_state"] != "declared"
                or key["constraint_ref"]["state"] != "known"
                or key["constraint_state"]["state"] != "known"
            ):
                raise ImportReadinessError("SOURCE_KEY_INVENTORY_INCOMPLETE")
        resolutions = obj["foreign_key_eligibility"]
        if len(resolutions) != len(obj["foreign_keys"]) or any(
            fk["declaration_state"] != "declared"
            or fk["constraint_ref"]["state"] != "known"
            or fk["constraint_state"]["state"] != "known"
            or fk["target_constraint_ref"]["state"] != "known"
            for fk in obj["foreign_keys"]
        ):
            raise ImportReadinessError("SOURCE_FOREIGN_KEY_UNRESOLVED")
        if any(
            resolution["eligibility"] != "eligible"
            or resolution["target_object_ref"] not in admitted
            for resolution in resolutions
        ):
            raise ImportReadinessError("SOURCE_FOREIGN_KEY_UNRESOLVED")
    return OfflineEvidence(intent=intent)


def reject_unqualified_target_operation(binding: object | None = None) -> None:
    """Do not contact a target, even when a caller supplies a binding.

    A binding is not verified by being present. A qualified writer, complete
    target baseline and independent import authority are not implemented here.
    """
    if binding is None:
        raise ImportReadinessError("TARGET_BINDING_ABSENT")
    raise ImportReadinessError("TARGET_IMPORT_UNQUALIFIED")
