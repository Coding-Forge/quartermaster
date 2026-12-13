"""PURE SYNTHETIC reconciliation; no implicit operator input or data movement.

All bytes, namespaces, mappings and gap claims are explicit arguments. No file,
SQLite, Delta, SQL, environment, clock, discovery, network or writer is used.
The output is a rehearsal manifest, NOT an import/activation permit. Mock
provenance never becomes authenticated governance. Legacy migration is refused:
I1 only admits captured revision-1 baselines and linked full corrections.
"""

from dataclasses import dataclass

from operational_history import (
    GroupCommand, HistoryState, _uuid, request_hash, validate_history,
)
from operational_records import (
    OperationalValidator, canonical_bytes, decode_json, digest, qualified_identity, require,
)
from sql_contract import Selection, sql_request_hash


@dataclass(frozen=True)
class SyntheticInventory:
    """Explicit synthetic snapshots, not paths or a source-discovery instruction.

    One selection, SQL receipt and canonical SQL audit envelope per retained
    group, with no outside writers in this synthetic rehearsal. selections retain the
    expected PRE-mutation heads (including explicit mock release-import choice).
    No assignments, binding events, gaps or receipts are fabricated here.
    """

    namespace_uid: str
    state: HistoryState
    selections: tuple[Selection, ...]
    receipts: tuple[bytes, ...]
    audit_envelopes: tuple[bytes, ...]
    synthetic_only: bool


@dataclass(frozen=True)
class Reconciliation:
    manifest: bytes
    manifest_hash: str
    matched: bool
    inspection_only: bool = True
    durable_or_permissions_proof: bool = False


def _inventory(value: SyntheticInventory, validator: OperationalValidator) -> dict:
    _uuid(value.namespace_uid)
    require(value.synthetic_only is True, "synthetic-input-required")
    require(type(value.selections) is tuple and type(value.receipts) is tuple
            and type(value.audit_envelopes) is tuple,
            "synthetic-input-required")
    groups = validate_history(value.state, validator)
    require(len(groups) == len(value.selections) == len(value.receipts) == len(value.audit_envelopes)
            and len(groups) > 0, "reconciliation-mismatch")
    records, revisions, segments, endpoints, links = set(), [], [], 0, 0
    releases, datasets, snapshots, sources, contracts = {}, {}, {}, {}, {}
    receipt_hashes, selection_hashes, audit_hashes = [], [], []
    binding_uid, use_case_uid = None, None
    for number, (group, selection, receipt_bytes) in enumerate(
        zip(groups, value.selections, value.receipts), 1,
    ):
        require(type(selection) is Selection, "synthetic-input-required")
        require(selection.namespace_uid == value.namespace_uid, "synthetic-input-required")
        require(group["change"]["origin"] == "mock-import"
                and group["release"]["approval_origin"] == "mock-import"
                and group["release"]["document"]["is_synthetic"] is True,
                "synthetic-input-required")
        if number == 1:
            require(selection.import_release is True
                    and selection.expected_catalog_revision == group["release"]["published_revision"] == 1
                    and selection.expected_assignment_revision == selection.expected_binding_revision == 0,
                    "contract-unsupported")
            binding_uid, use_case_uid = selection.binding_uid, selection.use_case_uid
        else:
            require(selection.import_release is False
                    and selection.expected_catalog_revision == 1
                    and selection.expected_assignment_revision == 1
                    and selection.expected_binding_revision == number - 1
                    and (selection.binding_uid, selection.use_case_uid) == (binding_uid, use_case_uid),
                    "reconciliation-mismatch")
        change = group["change"]
        command = GroupCommand(
            value.state.store_generation,
            tuple(sorted((record["record_uid"], record["revision"] - 1)
                         for record in group["records"])),
            change["request_id"], change["actor_ref"], change["reason"],
            canonical_bytes({key: val for key, val in group.items() if key != "change"}),
        )
        require(request_hash(command) == change["request_hash"], "integrity-mismatch")
        audit_document = {
            "domain": "ontology-i2-audit-v1", "group": group,
            "selection": selection.document(), "sql_request_hash": sql_request_hash(command, selection),
            "previous_audit_hash": audit_hashes[-1] if audit_hashes else None,
        }
        require(value.audit_envelopes[number - 1] == canonical_bytes(audit_document),
                "reconciliation-mismatch")
        audit_hash = digest(audit_document)
        audit_hashes.append(audit_hash)
        expected = {
            "domain": "ontology-i2-mutation-receipt-v1",
            "request_id": command.request_id, "sql_request_hash": sql_request_hash(command, selection),
            "store_generation": value.state.store_generation, "recorded_checkpoint": change["change_seq"],
            "change_hash": change["change_hash"],
            "audit_hash": audit_hash,
            "revisions": sorted([[record["record_uid"], record["revision"]] for record in group["records"]]),
            "catalog_revision": 1, "assignment_revision": 1, "binding_revision": number,
            "dataset_uid": group["dataset"]["dataset_uid"],
            "dataset_manifest_hash": group["dataset"]["manifest_hash"],
            "snapshot_uid": group["snapshot"]["snapshot_uid"],
            "snapshot_manifest_hash": group["snapshot"]["manifest_hash"],
            "origin": "mock-import", "inspection_only": True,
        }
        require(receipt_bytes == canonical_bytes(expected), "reconciliation-mismatch")
        receipt_hashes.append(digest(decode_json(receipt_bytes)))
        selection_hashes.append(digest(selection.document()))
        release = group["release"]
        release_uid = release["release_uid"]
        release_claim = {"release_hash": release["release_hash"],
                         "canonical_bytes_hash": digest(release["document"]),
                         "hash_domain": release["hash_domain"], "origin": release["approval_origin"],
                         "version_uid": release["version_uid"], "published_revision": release["published_revision"]}
        require(release_uid not in releases or releases[release_uid] == release_claim,
                "immutable-reference-conflict")
        releases[release_uid] = release_claim
        datasets[group["dataset"]["dataset_uid"]] = digest(group["dataset"])
        snapshots[group["snapshot"]["snapshot_uid"]] = digest(group["snapshot"])
        sources[group["source"]["source_uid"]] = digest(group["source"])
        for contract in group["contracts"]:
            uid = contract["contract_uid"]
            require(uid not in contracts or contracts[uid] == digest(contract), "integrity-mismatch")
            contracts[uid] = digest(contract)
        for record in group["records"]:
            identity = qualified_identity(group, record)
            # Compare full identity bytes, not hash-only identity equality.
            records.add((record["record_uid"], identity))
            revisions.append([record["record_uid"], record["revision"], record["content_hash"]])
            for segment in record["segments"]:
                segments.append([record["record_uid"], record["revision"], segment["segment_no"], digest(segment)])
                endpoints += len(segment["endpoints"])
                links += len(segment["input_links"])
    require(len({uid for uid, _ in records}) == len(records), "identity-mismatch")
    return {
        "domain": "ontology-i2-synthetic-inventory-v1",
        "namespace_uid": value.namespace_uid, "origin": "mock-import",
        "store_generation": value.state.store_generation,
        "committed_checkpoint": value.state.committed_checkpoint,
        "counts": {
            "groups": len(groups), "identities": len(records), "revisions": len(revisions),
            "segments": len(segments), "endpoints": endpoints, "evidence_links": links,
            "releases": len(releases), "datasets": len(datasets), "snapshots": len(snapshots),
            "assignments": 1, "bindings": len(groups), "receipts": len(receipt_hashes),
        },
        "keys": sorted([[uid, decode_json(identity)] for uid, identity in records],
                       key=lambda item: item[0]),
        "revisions": sorted(revisions), "segments": sorted(segments),
        "releases": releases, "datasets": datasets, "snapshots": snapshots,
        "sources": sources, "contracts": contracts,
        "group_hashes": [digest(group) for group in groups],
        "receipt_hashes": receipt_hashes, "selection_hashes": selection_hashes,
        "audit_hashes": audit_hashes,
        "history_completeness": value.state.history_completeness,
        "gaps": [dict(gap.__dict__) for gap in value.state.gaps],
        "mock_principals": sorted({group["change"]["actor_ref"] for group in groups}),
        "legacy_sources_accessed": [], "data_moved": False, "synthetic_only": True,
    }


def rehearse(
    source: SyntheticInventory, target: SyntheticInventory, *,
    validator: OperationalValidator,
) -> Reconciliation:
    """Require exact counts/keys/bytes/hash/gap/provenance reconciliation.

    Target must be independently supplied by the caller, not auto-generated.
    Same source and target does not establish a real migration or SQL guarantee.
    Full inventories remain bounded by I1 canonical encoding; overflow refuses,
    never omits a class or truncates to a passing partial report.
    """
    source_manifest = canonical_bytes(_inventory(source, validator))
    target_manifest = canonical_bytes(_inventory(target, validator))
    require(source_manifest == target_manifest, "reconciliation-mismatch")
    manifest = canonical_bytes({
        "domain": "ontology-i2-offline-rehearsal-v1",
        "inventory": decode_json(source_manifest),
        "source_inventory_hash": digest(decode_json(source_manifest)),
        "target_inventory_hash": digest(decode_json(target_manifest)),
        "matched": True, "inspection_only": True,
        "durable_or_permissions_proof": False,
    })
    return Reconciliation(manifest, digest(decode_json(manifest)), True)
