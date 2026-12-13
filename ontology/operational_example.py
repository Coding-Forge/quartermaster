"""Explicit pure construction of I1's baseline/correction; never run on import.

Requires a caller-supplied ALREADY published synthetic document. This helper
never publishes, changes governance, reads fixtures or creates approvals/pins.
All UUIDs are deterministic illustration handles, not registered authority.
The injected repository's transactional clock must supply checkpoints 10 and
25 to exercise this oracle; the commands themselves cannot choose a checkpoint.
"""

from copy import deepcopy
from dataclasses import dataclass
from uuid import UUID, uuid5

from operational_history import GroupCommand, RecordedStamp
from operational_records import (
    ROLES, RELEASE_DOMAIN, OperationalValidator, canonical_bytes, dataset_manifest,
    digest, record_hash, require, source_facts_hash,
)


_NAMESPACE = UUID("715a3b46-f4e2-44e1-a983-0b0ce2010001")


def _uid(name: str) -> str:
    return str(uuid5(_NAMESPACE, name))


@dataclass(frozen=True)
class SyntheticScenario:
    baseline: GroupCommand
    correction: GroupCommand
    baseline_stamp: RecordedStamp
    correction_stamp: RecordedStamp
    requires_record_uid: str
    evidence_record_uid: str
    effective_at: str = "2026-12-01T12:00:00Z"


def synthetic_scenario(
    released_catalog: dict, *, validator: OperationalValidator,
    store_generation: str,
) -> SyntheticScenario:
    """Build quantity 2 then linked quantity 3, with distinct dataset manifests.

    Supports the existing five definitions, including extra composite ENTITY key
    components of string/integer/boolean type. Additional nonkey domain fields,
    other definitions/grains or types need a separately versioned example/contract.
    No approval is inferred from this construction or from the supplied document.
    The result always remains mock-import, proposed-synthetic and inspection-only.
    """
    catalog = deepcopy(released_catalog)
    require(catalog.get("is_synthetic") is True
            and catalog.get("governance", {}).get("status") == "published",
            "release-unavailable")
    definitions = {
        definition["id"]: definition
        for field in ("entity_types", "relationship_types") for definition in catalog[field]
    }
    require(all(name in definitions for name in ROLES[:-1]), "contract-unsupported")
    source_id = definitions["supplier"]["binding"]["source_id"]
    source = {
        "tenant_uid": _uid("tenant"), "workspace_uid": _uid("workspace"),
        "source_uid": _uid("source"), "source_id": source_id,
    }
    release_uid = _uid("release:" + digest(catalog))
    contracts = []
    records = []
    facts = {
        "supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001",
        "program-id": "DEMO-PROG-001", "sole-source": True,
        "bom-id": "DEMO-BOM-001", "bom-quantity": 2,
    }
    for name in ROLES:
        kind = "entity" if name in ROLES[:3] else "relationship" if name in ROLES[3:5] else "evidence"
        definition_uid = None if kind == "evidence" else _uid("definition:" + name)
        contract = {
            "contract_uid": _uid("contract:" + name), "contract_version": "0.1.0",
            "schema_hash": validator.schema_hash, "release_uid": release_uid,
            "source_uid": source["source_uid"], "kind": kind, "definition_uid": definition_uid,
            "definition_id": name if kind != "evidence" else None,
            "evidence_kind": name if kind == "evidence" else None,
        }
        contracts.append(contract)
        if kind == "evidence":
            payload = {
                **facts, "as-of-date": "2026-12-01",
                "dataset-version": "quartermaster-starter-v1",
                "calculation-version": "direct-dependency-v1",
                "is-synthetic": True, "schedule-impact-calculated": False,
                "object-schema": "dbo", "object-name": "qm_gold_exposure_evidence",
            }
        else:
            definition = definitions[name]
            payload = {}
            for prop in definition["properties"]:
                field = prop["id"]
                if field in facts:
                    payload[field] = facts[field]
                else:
                    require(kind == "entity" and field in definition["key"], "contract-unsupported")
                    supported = {"string": "DEMO-KEY-001", "integer": 1, "boolean": True}
                    require(prop["data_type"] in supported, "contract-unsupported")
                    payload[field] = supported[prop["data_type"]]
        segment = {
            "segment_no": 1, "effective_from": "2026-12-01T00:00:00Z",
            "effective_to": "2026-12-02T00:00:00Z", "operation": "upsert",
            "snapshot_uid": _uid("snapshot:1"), "ingest_uid": _uid("ingest:1"),
            "calculation_uid": _uid("calculation:1") if kind == "evidence" else None,
            "classification": "synthetic", "payload": payload, "endpoints": [], "input_links": [],
        }
        record = {
            "record_uid": _uid("record:" + name), "kind": kind,
            "definition_uid": definition_uid, "definition_id": contract["definition_id"],
            "evidence_kind": contract["evidence_kind"], "contract_uid": contract["contract_uid"],
            "release_uid": release_uid, "source_uid": source["source_uid"], "key": [],
            "key_hash": "", "revision": 1, "prior_revision": None,
            "correction_of_revision": None, "segments": [segment], "content_hash": "",
        }
        if kind == "entity":
            record["key"] = [
                [field, next(prop["data_type"] for prop in definitions[name]["properties"] if prop["id"] == field),
                 payload[field]] for field in definitions[name]["key"]
            ]
        records.append(record)
    by_role = dict(zip(ROLES, records))
    for edge, first, last in (("supplies", "supplier", "part"), ("requires", "program", "part")):
        record = by_role[edge]
        for direction, endpoint in (("source", first), ("target", last)):
            record["segments"][0]["endpoints"].append({
                "direction": direction, "record_uid": by_role[endpoint]["record_uid"],
            })
            record["key"].extend([
                [f"{direction}.{field}", kind, value] for field, kind, value in by_role[endpoint]["key"]
            ])
    evidence = by_role["direct-dependency"]
    evidence["key"] = [
        ["object-schema", "string", "dbo"], ["object-name", "string", "qm_gold_exposure_evidence"],
        ["bom-id", "string", "DEMO-BOM-001"],
    ]
    evidence["segments"][0]["input_links"] = [
        {"role": name, "record_uid": by_role[name]["record_uid"], "revision": 1, "segment_no": 1}
        for name in ROLES[:-1]
    ]
    baseline = {
        "schema_version": "0.1.0", "mode": "proposed-synthetic-offline",
        "group_uid": _uid("group"), "source": source, "contracts": contracts, "records": records,
        "release": {
            "release_uid": release_uid, "version_uid": _uid("version:" + digest(catalog)),
            "published_revision": 1, "hash_domain": RELEASE_DOMAIN,
            "release_hash": digest(catalog), "approval_origin": "mock-import", "document": catalog,
        },
        "snapshot": {}, "dataset": {}, "provenance": {},
    }
    _finish(baseline, 1)
    correction = deepcopy(baseline)
    for record in correction["records"]:
        record["revision"], record["prior_revision"], record["correction_of_revision"] = 2, 1, 1
        segment = record["segments"][0]
        segment["snapshot_uid"], segment["ingest_uid"] = _uid("snapshot:2"), _uid("ingest:2")
        for link in segment["input_links"]:
            link["revision"] = 2
        if record["kind"] == "evidence":
            segment["calculation_uid"] = _uid("calculation:2")
        if "bom-quantity" in segment["payload"]:
            segment["payload"]["bom-quantity"] = 3
    _finish(correction, 2)

    def command(proposal: dict, revision: int) -> GroupCommand:
        return GroupCommand(
            store_generation,
            tuple(sorted((record["record_uid"], revision - 1) for record in records)),
            _uid(f"request:{revision}"), "synthetic-author",
            "Synthetic baseline; no legacy history asserted." if revision == 1
            else "Synthetic linked correction from quantity 2 to 3; old bytes retained.",
            canonical_bytes(proposal),
        )

    return SyntheticScenario(
        command(baseline, 1), command(correction, 2),
        RecordedStamp(10, "2026-12-13T15:00:00Z"),
        RecordedStamp(25, "2026-12-13T16:00:00Z"),
        by_role["requires"]["record_uid"], evidence["record_uid"],
    )


def _finish(group: dict, revision: int) -> None:
    """Populate content-addressed proposed manifests without publishing anything."""
    snapshot_uid = _uid(f"snapshot:{revision}")
    manifest = {
        "domain": "ontology-synthetic-source-manifest-v1", "source": group["source"],
        "snapshot_uid": snapshot_uid, "as_of_date": "2026-12-01",
        "object_schema": "dbo", "object_name": "qm_gold_exposure_evidence",
        "completeness": "one-synthetic-group-only",
        "effective_time_assumption": "synthetic-daily-interval-not-source-history",
        "input_hash": source_facts_hash(group),
    }
    group["snapshot"] = {
        "snapshot_uid": snapshot_uid, "source_uid": group["source"]["source_uid"],
        "as_of_date": "2026-12-01", "manifest": manifest, "manifest_hash": digest(manifest),
    }
    group["provenance"] = {
        "ingest_uid": _uid(f"ingest:{revision}"), "snapshot_uid": snapshot_uid,
        "input_manifest_hash": digest(manifest), "transform_version": "proposed-synthetic-import-v1",
        "transform_hash": digest({"transform": "synthetic-identity-only-v1"}),
        "calculation_uid": _uid(f"calculation:{revision}"), "calculation_version": "direct-dependency-v1",
        "calculation_code_hash": digest({"calculation": "synthetic-direct-dependency-only-v1"}),
        "parameter_hash": digest({"scope": "one-synthetic-group-only"}),
    }
    for record in group["records"]:
        record["key_hash"] = digest(record["key"])
        record["content_hash"] = record_hash(record)
    group["dataset"] = {
        "dataset_uid": _uid(f"dataset:{revision}"), "release_uid": group["release"]["release_uid"],
        "source_uid": group["source"]["source_uid"], "snapshot_uid": snapshot_uid,
        "snapshot_manifest_hash": digest(manifest), "dataset_version": "quartermaster-starter-v1",
        "calculation_version": "direct-dependency-v1",
    }
    group["dataset"]["manifest"] = dataset_manifest(group)
    group["dataset"]["manifest_hash"] = digest(group["dataset"]["manifest"])
