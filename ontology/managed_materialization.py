"""Concrete source-derived native SQL projections, never synthetic row setup."""

import base64
import hashlib
from uuid import uuid4

from contracts.validate import validate_catalog
from adapters.managed_reader import rows
from managed_canonical import (
    CODEC_FINGERPRINT, ManagedError, canonical, decode, digest, require,
)
from managed_contracts import CatalogRecord, CopyCatalog, SaveCatalog, Stamp
from managed_import import (
    ACTUAL_CAPTURE_ADMISSION, CaptureAdmission, PreparedDataset, SourceMapping, prepare_dataset,
)


def _uid():
    return str(uuid4())


def _preserve(old, new):
    require(old["sources"] == new["sources"], "source-mapping-change-unsupported")
    for collection in ("entity_types", "relationship_types"):
        previous = {d["id"]: d for d in old[collection]}
        proposed = {d["id"]: d for d in new[collection]}
        require(set(previous) <= set(proposed), "definition-removal-unsupported")
        for identity, before in previous.items():
            after = proposed[identity]
            for field in ("key", "source", "target", "cardinality"):
                require(before.get(field) == after.get(field), "identity-change-unsupported")
            for field in ("source_id", "object_schema", "object_name", "duplicate_policy"):
                require(before["binding"].get(field) == after["binding"].get(field),
                        "identity-change-unsupported")
            for prop, column in before["binding"]["property_columns"].items():
                require(after["binding"]["property_columns"].get(prop) == column,
                        "mapping-change-unsupported")
            require({p["id"] for p in before["properties"]}
                    <= {p["id"] for p in after["properties"]}, "property-removal-unsupported")
    for field in ("owner_ref", "metadata_policy_ref"):
        require(old["governance"].get(field) == new["governance"].get(field),
                "policy-change-unsupported")


class SourceCatalogValidation:
    def validate(self, document):
        canonical(document, 786432)
        try:
            validate_catalog(document)
        except (ValueError, KeyError, TypeError):
            raise ManagedError("catalog-invalid") from None
        governance = document["governance"]
        require(governance["status"] == "draft" and all(
            governance[k] is None for k in ("reviewed_by", "reviewed_at", "published_at")
        ), "draft-required")


class ManagedMaterializer:
    """Uses supplied actual capture bytes and independently qualified mappings.

    SourceMapping is protected configuration, not browser input. New logical
    definitions require an admitted mapping; no name-based join/meaning is
    inferred. The source-wide templates can include explicitly blocked coverage.
    """

    def __init__(self, *, source_materials: tuple[PreparedDataset, ...],
                 raw_manifests: dict[str, bytes], raw_captures: dict[str, dict[str, bytes]],
                 float64_verifiers: dict, reader, now,
                 capture_admission: CaptureAdmission = ACTUAL_CAPTURE_ADMISSION,
                 retained_capture_objects=None):
        self.materials = tuple(source_materials)
        self.raw_manifests, self.raw_captures = dict(raw_manifests), dict(raw_captures)
        self.float64_verifiers, self.reader, self.now = dict(float64_verifiers), reader, now
        self.validator = SourceCatalogValidation()
        require(type(capture_admission) is CaptureAdmission, "capture-admission-invalid")
        self.capture_admission = capture_admission
        self.retained_capture_objects = dict(retained_capture_objects or {})

    def _definition(self, mapping, obj, definition, catalog_definitions):
        from managed_import import _raw_json
        capture = _raw_json(self.raw_captures[mapping.source_uid][obj.object_name])
        columns = {c["column_name"]: c for c in capture["columns"]}
        property_map = definition["binding"]["property_columns"]
        supported = {"varchar": "string", "int": "integer", "bigint": "integer",
                     "bit": "boolean", "date": "date", "float": "number"}
        for prop in definition["properties"]:
            require(prop["id"] in property_map and property_map[prop["id"]] in columns,
                    "property-column-unqualified")
            column_name = property_map[prop["id"]]
            descriptor = columns[column_name]
            require(supported.get(descriptor["type_name"]) == prop["data_type"],
                    "property-physical-type-mismatch")
            if not prop["nullable"]:
                ordinal = next(i for i, c in enumerate(capture["columns"])
                               if c["column_name"] == column_name)
                require(all(row[ordinal]["type"] != "null" for row in capture["rows"]),
                        "property-null-mismatch")
        if obj.kind == "entity":
            require([property_map[p] for p in definition["key"]] == obj.key_columns,
                    "entity-key-mapping-mismatch")
        elif obj.kind == "relationship":
            for endpoint in obj.endpoints:
                declared = definition[endpoint.direction]
                key = ("entity", declared["entity_type_id"])
                require(key in catalog_definitions, "endpoint-definition-unavailable")
                entity = catalog_definitions[key]
                if type(entity) is tuple:
                    entity = entity[1]
                targets = [m for m in mapping.objects if (
                    m.kind == "entity" and m.definition_id == declared["entity_type_id"]
                    and m.disposition == "included"
                )]
                require(len(targets) == 1 and targets[0].object_name == endpoint.object_name,
                        "endpoint-mapping-unqualified")
                ordered = [(entity["binding"]["property_columns"][prop],
                            declared["key_columns"][prop]) for prop in entity["key"]]
                require(ordered == endpoint.key_columns, "endpoint-key-mapping-mismatch")

    def bundle_hash(self):
        return digest("source-manifest", {
            "codec_fingerprint": CODEC_FINGERPRINT,
            "sources": sorted([{
                "source_uid": s.mapping.source_uid, "registry_id": s.mapping.registry_id,
                "registry_revision": s.mapping.registry_revision,
                "source_binding_sha256": s.mapping.source_binding_sha256,
                "capture_manifest_sha256": s.mapping.capture_manifest_sha256,
                "captures": s.raw_capture_hashes,
            } for s in self.materials], key=lambda s: s["source_uid"]),
        })

    async def _state(self, session, intent):
        if "initialization" in intent.proposed:
            from managed_initialization import InitializationDescriptor, require_empty_core
            descriptor = InitializationDescriptor.model_validate(intent.proposed["initialization"])
            require(intent.operation == "ontology.import-dataset"
                    and intent.expected.checkpoint == 0
                    and descriptor.store_generation == intent.expected.store_generation
                    and descriptor.request_uuid == intent.request_uuid,
                    "initialization-intent-mismatch")
            await require_empty_core(session, descriptor)
            return {"store_generation": descriptor.store_generation, "last_change": 0,
                    "last_audit_hash": None}
        state = await self.reader.state(session)
        require(state["store_generation"] == intent.expected.store_generation
                and state["last_change"] == intent.expected.checkpoint, "selection-stale", 409)
        return state

    async def _version(self, session, catalog_id, version):
        found = await rows(session,
            "SELECT c.catalog_uid,v.version_uid,v.head_revision,r.state,r.document_hash,"
            "r.source_manifest_hash,"
            "CASE WHEN DATALENGTH(r.document_bytes)<=1048576 THEN r.document_bytes END AS document_bytes "
            "FROM ontology_i2.Catalog c JOIN ontology_i2.CatalogVersion v ON v.catalog_uid=c.catalog_uid "
            "JOIN ontology_i2.CatalogRevision r ON r.version_uid=v.version_uid AND r.revision=v.head_revision "
            "WHERE c.catalog_id=? AND v.catalog_version=?", (catalog_id, version))
        require(len(found) == 1, "resource-unavailable", 404)
        row = found[0]
        require(type(row["document_bytes"]) is bytes
                and hashlib.sha256(row["document_bytes"]).hexdigest() == row["document_hash"],
                "integrity-mismatch", 503)
        row["catalog"] = decode(row["document_bytes"])
        return row

    @staticmethod
    def _conflict(intent, code, current_revision, current_manifest):
        expected = intent.proposed.get("expected_revision",
                                       intent.proposed.get("expected_source_revision"))
        raise ManagedError(code, 409, conflict={
            "code": code, "outcome": "not-applied", "request_uuid": intent.request_uuid,
            "expected_revision": expected, "current_revision": current_revision,
            "expected_source_manifest_hash": intent.proposed["expected_source_manifest_hash"],
            "current_source_manifest_hash": current_manifest,
        })

    def _journal(self, intent, prepared, state, result, changes):
        sequence = state["last_change"] + 1
        occurred = self.now()
        envelope = {
            "format": "ontology-managed-change-v1", "operation": intent.operation,
            "request_id": intent.request_uuid, "request_hash": intent.request_hash(),
            "actor_ref": intent.subject.actor_ref,
            "subject": {"tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid},
            "reason": intent.proposed.get("catalog", {}).get("governance", {}).get("change_summary",
                       intent.proposed.get("change_summary", intent.operator_approval_reference)),
            "authority_intent_reference": prepared.reference,
            "authority_intent_hash": prepared.intent_hash, "changes": changes,
        }
        change_hash = digest("record-content", envelope)
        audit_hash = digest("record-content", {
            "format": "ontology-managed-audit-v1", "previous": state["last_audit_hash"],
            "change_hash": change_hash, "sequence": sequence,
        })
        submission_hash = digest("request", {
            "operation": intent.operation, "operation_version": "1",
            "request_uuid": intent.request_uuid,
            "subject": {"tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid},
            "target": intent.target, "proposed": intent.proposed,
        })
        saved = result.model_dump(mode="json") if isinstance(result, CatalogRecord) else result
        receipt = {
            "format": "ontology-managed-receipt-v1", "request_uuid": intent.request_uuid,
            "request_hash": intent.request_hash(), "submission_hash": submission_hash,
            "intent_hash": prepared.intent_hash, "intent_reference": prepared.reference,
            "binding_reference": prepared.binding_reference,
            "subject": {"tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid},
            "operation": intent.operation, "target": intent.target,
            "store_generation": intent.expected.store_generation, "change_seq": sequence,
            "changes": changes, "saved_result": saved,
        }
        return {
            "change_seq": sequence, "recorded_at": occurred, "change_hash": change_hash,
            "previous_audit_hash": state["last_audit_hash"], "audit_hash": audit_hash,
            "envelope": canonical(envelope), "receipt_bytes": canonical(receipt),
            "receipt_hash": digest("record-content", receipt),
        }

    async def catalog(self, session, intent, prepared):
        state = await self._state(session, intent)
        bundle_hash = self.bundle_hash()
        copy = intent.operation == "ontology.copy-catalog-version"
        request = (CopyCatalog if copy else SaveCatalog).model_validate(intent.proposed)
        target = intent.target
        source = await self._version(
            session, request.source_catalog_id if copy else target["catalog_id"],
            request.source_version if copy else target["catalog_version"],
        )
        expected_revision = request.expected_source_revision if copy else request.expected_revision
        if source["head_revision"] != expected_revision:
            self._conflict(intent, "source-revision-conflict" if copy else "revision-conflict",
                           source["head_revision"], bundle_hash)
        if request.expected_source_manifest_hash != bundle_hash:
            self._conflict(intent, "source-manifest-conflict", source["head_revision"], bundle_hash)
        if not copy:
            require(source["state"] == "draft", "draft-required", 409)
            document = decode(canonical(request.catalog))
            catalog_uid, version_uid = source["catalog_uid"], source["version_uid"]
            revision = source["head_revision"] + 1
        else:
            document = decode(canonical(source["catalog"]))
            document.update(catalog_id=target["catalog_id"], catalog_version=request.catalog_version,
                            name=request.name, description=request.description)
            document["governance"].update(
                status="draft", reviewed_by=None, reviewed_at=None, published_at=None,
                change_summary=request.change_summary,
            )
            catalogs = await rows(session,
                "SELECT catalog_uid FROM ontology_i2.Catalog WHERE catalog_id=?",
                (target["catalog_id"],))
            catalog_uid = catalogs[0]["catalog_uid"] if catalogs else _uid()
            exists = await rows(session,
                "SELECT version_uid FROM ontology_i2.CatalogVersion "
                "WHERE catalog_uid=? AND catalog_version=?", (catalog_uid, request.catalog_version))
            if exists:
                self._conflict(intent, "destination-exists", None, bundle_hash)
            version_uid, revision = _uid(), 1
        self.validator.validate(document)
        require(document["catalog_id"] == target["catalog_id"]
                and document["catalog_version"] == target["catalog_version"], "catalog-target-mismatch")
        _preserve(source["catalog"], document)
        # Compare all retained versions so logical IDs cannot be recycled through
        # a different version or by removing/reintroducing them.
        old_documents = await rows(session,
            "SELECT CASE WHEN DATALENGTH(r.document_bytes)<=1048576 THEN r.document_bytes END AS document_bytes "
            "FROM ontology_i2.CatalogRevision r JOIN ontology_i2.CatalogVersion v ON v.version_uid=r.version_uid "
            "WHERE v.catalog_uid=?", (catalog_uid,), maximum=101, capacity=8388608)
        require(len(old_documents) <= 100, "capacity-exceeded", 503)
        for old in old_documents:
            _preserve(decode(old["document_bytes"]), document)
        persisted = await rows(session,
            "SELECT definition_uid,kind,definition_id FROM ontology_i2.DefinitionIdentity "
            "WHERE catalog_uid=?", (catalog_uid,), maximum=1000, capacity=262144)
        definition_ids = {(d["kind"], d["definition_id"]): d["definition_uid"] for d in persisted}
        definitions = []
        catalog_definitions = {}
        for kind, field in (("entity", "entity_types"), ("relationship", "relationship_types")):
            for definition in document[field]:
                uid = definition_ids.get((kind, definition["id"]), _uid())
                definitions.append({"definition_uid": uid, "kind": kind, "definition_id": definition["id"]})
                catalog_definitions[(kind, definition["id"])] = (uid, definition)
        materials, coverage = [], []
        used = set()
        for original in self.materials:
            object_maps = []
            for obj in original.mapping.objects:
                if obj.disposition != "included" or obj.kind == "evidence":
                    object_maps.append(obj)
                    continue
                require((obj.kind, obj.definition_id) in catalog_definitions, "definition-removal-unsupported")
                uid, definition = catalog_definitions[(obj.kind, obj.definition_id)]
                binding = definition["binding"]
                require(binding["source_id"] == original.mapping.source_id
                        and binding["object_schema"] == obj.object_schema
                        and binding["object_name"] == obj.object_name,
                        "mapping-source-unqualified")
                # This slice does not reinterpret source grain or invent a new
                # definition. An additional independently qualified object map
                # can explicitly authorize a new definition before a save.
                require(binding["property_columns"] == obj.property_columns,
                        "mapping-change-unqualified")
                self._definition(original.mapping, obj, definition, catalog_definitions)
                object_maps.append(obj.model_copy(update={"definition_uid": uid}))
                used.add((obj.kind, obj.definition_id))
            mapping = original.mapping.model_copy(update={
                "version_uid": version_uid, "catalog_revision": revision,
                "contract_uid": _uid(), "objects": object_maps,
            })
            material = prepare_dataset(
                raw_manifest=self.raw_manifests[mapping.source_uid],
                captures=self.raw_captures[mapping.source_uid], mapping=mapping,
                float64_verifier=self.float64_verifiers.get(mapping.source_uid),
                admission=self.capture_admission,
            )
            materials.append(material)
            for entry in material.coverage:
                value = entry.model_dump(mode="json")
                if value not in coverage:
                    coverage.append(value)
        require(used == set(catalog_definitions), "definition-mapping-unqualified")
        mapping_hash = digest("mapping", {
            "source_mappings": sorted([m.mapping_hash for m in materials]),
            "codec_fingerprint": CODEC_FINGERPRINT,
        })
        raw_document = canonical(document, 786432)
        result = CatalogRecord(
            catalog_id=target["catalog_id"], catalog_version=target["catalog_version"],
            revision=revision, state="draft", document_hash=hashlib.sha256(raw_document).hexdigest(),
            source_manifest_hash=bundle_hash, mapping_hash=mapping_hash, catalog=document,
            datasets=[], coverage=coverage,
            stamp=Stamp(store_generation=intent.expected.store_generation,
                        checkpoint=state["last_change"] + 1),
        )
        changes = [{
            "kind": "catalog", "uid": version_uid,
            "prior_revision": None if copy else source["head_revision"],
            "revision": revision, "before_hash": None if copy else source["document_hash"],
            "after_hash": result.document_hash,
            "copy_source": ({"version_uid": source["version_uid"],
                             "revision": source["head_revision"]} if copy else None),
        }]
        journal = self._journal(intent, prepared, state, result, changes)
        contracts = [{
            "contract_uid": m.mapping.contract_uid, "source_uid": m.mapping.source_uid,
            "contract_hex": canonical({
                "format": "ontology-source-contract-v1",
                "mapping": m.mapping.model_dump(mode="json"),
                "mapping_hash": m.mapping_hash, "source_manifest": m.source_manifest,
                "source_manifest_hash": m.source_manifest_hash,
                "catalog_source_bundle_hash": bundle_hash,
            }).hex(),
        } for m in materials]
        params = {
            "operation": intent.operation, "generation": intent.expected.store_generation,
            "expected_checkpoint": intent.expected.checkpoint,
            "request_id": intent.request_uuid, "request_hash": intent.request_hash(),
            "catalog_uid": catalog_uid, "catalog_id": target["catalog_id"],
            "version_uid": version_uid, "catalog_version": target["catalog_version"],
            "expected_revision": 0 if copy else request.expected_revision,
            "expected_source_manifest_hash": bundle_hash,
            "source_version_uid": source["version_uid"] if copy else None,
            "expected_source_revision": source["head_revision"] if copy else None,
            "document_bytes": raw_document, "document_hash": result.document_hash,
            "mapping_hash": mapping_hash, "definitions_json": canonical(definitions).decode("utf-8"),
            "contracts_json": canonical(contracts).decode("utf-8"),
            "actor_ref": intent.subject.actor_ref, "namespace_uid": catalog_uid, **journal,
        }
        return params, result

    async def dataset(self, session, intent, prepared):
        state = await self._state(session, intent)
        initial = intent.proposed.get("initialization")
        from managed_capture_inputs import prepared_dataset
        claimed = prepared_dataset(intent.proposed, self.retained_capture_objects)
        mapping = claimed.mapping
        actual = prepare_dataset(
            raw_manifest=base64.b64decode(claimed.raw_manifest_base64, validate=True),
            captures={k: base64.b64decode(v, validate=True) for k, v in claimed.raw_captures_base64.items()},
            mapping=mapping, float64_verifier=self.float64_verifiers.get(mapping.source_uid),
            admission=self.capture_admission,
        )
        require(actual.model_dump(mode="json") == claimed.model_dump(mode="json"),
                "prepared-import-mismatch")
        if initial is None:
            contracts = await rows(session,
                "SELECT CASE WHEN DATALENGTH(contract_bytes)<=1048576 THEN contract_bytes END AS contract_bytes "
                "FROM ontology_i2.RecordContract WHERE contract_uid=? AND source_uid=? AND version_uid=? "
                "AND catalog_revision=? AND release_uid IS NULL",
                (mapping.contract_uid, mapping.source_uid, mapping.version_uid, mapping.catalog_revision))
            require(len(contracts) == 1 and type(contracts[0]["contract_bytes"]) is bytes,
                    "contract-unavailable", 409)
            contract = decode(contracts[0]["contract_bytes"])
            initial_projection = None
        else:
            initial_projection = self._initial_projection(initial, actual)
            contract = next(c for c in initial["source_wide_contracts"]
                            if c["mapping"]["contract_uid"] == mapping.contract_uid)
        require(contract["mapping_hash"] == actual.mapping_hash
                and contract["source_manifest_hash"] == actual.source_manifest_hash,
                "contract-mapping-conflict", 409)
        identified = {}
        for record in actual.records:
            identity = record.identity
            found = await rows(session,
                "SELECT m.record_uid,m.head_revision,"
                "CASE WHEN DATALENGTH(m.identity_bytes)<=1048576 THEN m.identity_bytes END AS identity_bytes,"
                "v.content_hash,CASE WHEN DATALENGTH(v.record_bytes)<=1048576 "
                "THEN v.record_bytes END AS record_bytes "
                "FROM ontology_i2.ManagedRecord m LEFT JOIN ontology_i2.RecordRevision v "
                "ON v.record_uid=m.record_uid AND v.revision=m.head_revision "
                "WHERE m.source_uid=? AND m.key_hash=? AND "
                "((m.definition_uid=? AND m.record_kind=?) OR (m.evidence_kind=? AND m.record_kind='evidence'))",
                (mapping.source_uid, record.identity_hash, identity["definition_uid"],
                 identity["kind"], identity["evidence_kind"]))
            if found:
                old = found[0]
                require(type(old["identity_bytes"]) is bytes and type(old["record_bytes"]) is bytes
                        and old["identity_bytes"] == canonical(identity)
                        and digest("record-content", decode(old["record_bytes"])) == old["content_hash"],
                        "identity-or-content-integrity-mismatch", 503)
            else:
                old = {"record_uid": _uid(), "head_revision": 0, "content_hash": None, "record_bytes": None}
            identified[record.identity_hash] = {**old, "prepared": record}
        pending, resolved, record_rows, endpoints, inputs = dict(identified), {}, [], [], []
        while pending:
            ready = [key for key, value in pending.items()
                     if all(input_hash in resolved for _, input_hash in value["prepared"].input_identities)]
            require(bool(ready), "evidence-cycle-or-input-unavailable")
            for identity_hash in sorted(ready):
                old = pending.pop(identity_hash)
                record, uid = old["prepared"], old["record_uid"]
                endpoint_map = {}
                for direction, endpoint_hash in record.endpoint_identities.items():
                    require(endpoint_hash in identified
                            and identified[endpoint_hash]["prepared"].identity["kind"] == "entity",
                            "endpoint-unavailable")
                    endpoint_map[direction] = identified[endpoint_hash]["record_uid"]
                input_refs = [{
                    "record_uid": resolved[input_hash]["record_uid"],
                    "revision": resolved[input_hash]["selected_revision"], "segment_no": 1, "role": role,
                } for role, input_hash in record.input_identities]
                payload = {**record.content, "endpoints": endpoint_map, "inputs": input_refs}
                raw = canonical(payload)
                content_hash = digest("record-content", payload)
                unchanged = old["record_bytes"] == raw and old["content_hash"] == content_hash
                revision = old["head_revision"] if unchanged else old["head_revision"] + 1
                row = {
                    "record_uid": uid, "record_kind": record.identity["kind"],
                    "definition_uid": record.identity["definition_uid"],
                    "evidence_kind": record.identity["evidence_kind"],
                    "identity_hash": identity_hash, "identity_hex": canonical(record.identity).hex(),
                    "expected_revision": old["head_revision"], "selected_revision": revision,
                    "content_hash": content_hash, "record_hex": raw.hex(),
                    "segment_hex": canonical({
                        "snapshot_uid": mapping.snapshot_uid, "source_record": payload["source_record"],
                        "validity": {"known": False}, "calculation_uid": None,
                    }).hex(),
                }
                resolved[identity_hash] = row
                record_rows.append(row)
                endpoints.extend({"record_uid": uid, "direction": d, "entity_record_uid": entity}
                                 for d, entity in endpoint_map.items())
                inputs.extend({"record_uid": uid, "ordinal": i + 1,
                               "input_record_uid": ref["record_uid"], "input_revision": ref["revision"],
                               "input_segment_no": 1, "role": ref["role"]}
                              for i, ref in enumerate(input_refs))
        history = {"status": actual.history_status, "gaps": actual.history_gaps}
        members = sorted([{
            "record_uid": r["record_uid"], "revision": r["selected_revision"], "segment_no": 1,
            "identity_hash": r["identity_hash"], "content_hash": r["content_hash"],
        } for r in record_rows], key=lambda r: r["record_uid"])
        # Never infer captured source totals from managed membership.
        from managed_import import _raw_json
        counts = {name: _raw_json(base64.b64decode(raw))["row_count"]
                  for name, raw in actual.raw_captures_base64.items()}
        source_rows = sum(counts.values())
        dataset = {
            "format": "ontology-managed-dataset-v1", "dataset_uid": mapping.dataset_uid,
            "source_uid": mapping.source_uid, "contract_uid": mapping.contract_uid,
            "version_uid": mapping.version_uid, "catalog_revision": mapping.catalog_revision,
            "snapshot_uid": mapping.snapshot_uid, "snapshot_manifest_hash": actual.source_manifest_hash,
            "mapping_hash": actual.mapping_hash, "members": members,
            "coverage": [c.model_dump(mode="json") for c in actual.coverage], "history": history,
            "source_contexts": actual.source_manifest["contexts"],
            "capture_interval": actual.source_manifest["capture_interval"],
            "raw_reconciliation": {
                "captured_rows": source_rows, "managed_records": len(record_rows),
                "accepted_source_rows": sum(counts[obj.object_name] for obj in mapping.objects
                                            if obj.disposition == "included"),
                "rejected_source_rows": 0,
                "excluded_source_rows": sum(counts[obj.object_name] for obj in mapping.objects
                                            if obj.disposition == "excluded"),
                "blocked_source_rows": sum(counts[obj.object_name] for obj in mapping.objects
                                           if obj.disposition == "blocked"),
                "source_rows_by_object": counts,
                "membership_by_kind": {kind: sum(r["record_kind"] == kind for r in record_rows)
                                       for kind in ("entity", "relationship", "evidence")},
                "reused_revisions": sum(r["selected_revision"] == r["expected_revision"] for r in record_rows),
                "appended_revisions": sum(r["selected_revision"] != r["expected_revision"] for r in record_rows),
                "by_definition": [{
                    "source_object": obj.object_name, "kind": obj.kind,
                    "definition_uid": obj.definition_uid, "evidence_kind": obj.evidence_kind,
                    "source_rows": counts[obj.object_name], "captured_rows": counts[obj.object_name],
                    "accepted_source_rows": counts[obj.object_name], "rejected_source_rows": 0,
                    "managed_records": sum(
                        r["record_kind"] == obj.kind and r["definition_uid"] == obj.definition_uid
                        and r["evidence_kind"] == obj.evidence_kind for r in record_rows),
                    "reused_revisions": sum(
                        r["record_kind"] == obj.kind and r["definition_uid"] == obj.definition_uid
                        and r["evidence_kind"] == obj.evidence_kind
                        and r["selected_revision"] == r["expected_revision"] for r in record_rows),
                    "appended_revisions": sum(
                        r["record_kind"] == obj.kind and r["definition_uid"] == obj.definition_uid
                        and r["evidence_kind"] == obj.evidence_kind
                        and r["selected_revision"] != r["expected_revision"] for r in record_rows),
                } for obj in mapping.objects if obj.disposition == "included"],
            },
        }
        dataset_hash = digest("dataset-manifest", dataset)
        result = {
            "dataset_uid": mapping.dataset_uid, "manifest_hash": dataset_hash,
            "contract_uid": mapping.contract_uid, "catalog_revision": mapping.catalog_revision,
            "source_manifest_hash": actual.source_manifest_hash,
            "checkpoint": state["last_change"] + 1,
        }
        changes = [{
            "kind": "record", "uid": r["record_uid"], "prior_revision": r["expected_revision"],
            "revision": r["selected_revision"], "before_hash": identified[r["identity_hash"]]["content_hash"],
            "after_hash": r["content_hash"],
        } for r in record_rows]
        changes.append({"kind": "dataset", "uid": mapping.dataset_uid, "manifest_hash": dataset_hash})
        if initial_projection is not None:
            changes.append({
                "kind": "catalog", "uid": initial_projection["version_uid"],
                "prior_revision": None, "revision": 1,
                "before_hash": None, "after_hash": initial_projection["document_hash"],
                "initialization": {
                    "expected_store_state": "absent",
                    "generation_custody_reference": initial_projection["generation_custody_reference"],
                    "physical_schema_fingerprint": initial_projection["physical_schema_fingerprint"],
                },
            })
        journal = self._journal(intent, prepared, state, result, changes)
        batch = {
            "source_uid": mapping.source_uid, "contract_uid": mapping.contract_uid,
            "version_uid": mapping.version_uid, "catalog_revision": mapping.catalog_revision,
            "snapshot_uid": mapping.snapshot_uid, "snapshot_hash": actual.source_manifest_hash,
            "snapshot_hex": canonical(actual.source_manifest).hex(),
            "dataset_uid": mapping.dataset_uid, "dataset_hash": dataset_hash,
            "dataset_hex": canonical(dataset).hex(), "ingest_uid": mapping.ingest_uid,
            "ingest_hex": canonical({
                "origin": "operator-import", "approval_reference": intent.operator_approval_reference,
                "raw_capture_hashes": actual.raw_capture_hashes, "source_event_time": None,
            }).hex(),
            "request_id": intent.request_uuid, "request_hash": intent.request_hash(),
            "actor_ref": intent.subject.actor_ref, "namespace_uid": mapping.source_uid,
            "recorded_at": journal["recorded_at"], "change_hash": journal["change_hash"],
            "audit_hash": journal["audit_hash"], "envelope_hex": journal["envelope"].hex(),
            "receipt_hex": journal["receipt_bytes"].hex(), "receipt_hash": journal["receipt_hash"],
            "records": record_rows, "endpoints": endpoints, "inputs": inputs,
            "gaps_hex": canonical(actual.history_gaps).hex(),
        }
        if initial_projection is not None:
            batch["initialization"] = initial_projection
        return batch, result

    def _initial_projection(self, initial: dict, first: PreparedDataset) -> dict:
        from managed_initialization import InitializationDescriptor

        descriptor = InitializationDescriptor.model_validate(initial)
        document = descriptor.initial_catalog
        self.validator.validate(document)
        require(first.mapping.version_uid == descriptor.version_uid
                and first.mapping.catalog_revision == 1, "initial-contract-mismatch")
        catalog_definitions = {
            (kind, d["id"]): d for kind, field in (
                ("entity", "entity_types"), ("relationship", "relationship_types")
            ) for d in document[field]
        }
        definitions = {}
        sources, contracts, materials = [], [], []
        for material in self.materials:
            if material.mapping.source_uid == first.mapping.source_uid:
                material = first
            mapping = material.mapping
            require(mapping.version_uid == descriptor.version_uid and mapping.catalog_revision == 1,
                    "initial-contract-mismatch")
            for obj in mapping.objects:
                if obj.disposition != "included" or obj.kind == "evidence":
                    continue
                key = (obj.kind, obj.definition_id)
                require(key in catalog_definitions, "definition-mapping-unqualified")
                definition = catalog_definitions[key]
                binding = definition["binding"]
                require(binding["source_id"] == mapping.source_id
                        and binding["object_schema"] == obj.object_schema
                        and binding["object_name"] == obj.object_name
                        and binding["property_columns"] == obj.property_columns,
                        "definition-mapping-unqualified")
                self._definition(mapping, obj, definition, catalog_definitions)
                require(key not in definitions or definitions[key] == obj.definition_uid,
                        "initial-definition-conflict")
                definitions[key] = obj.definition_uid
            source = {
                "source_uid": mapping.source_uid, "tenant_uid": mapping.tenant_uid,
                "workspace_uid": mapping.workspace_uid, "source_id": mapping.source_id,
                "registry_id": mapping.registry_id, "registry_revision": mapping.registry_revision,
                "physical_item_evidence_reference": mapping.physical_item_evidence_reference,
                "source_binding_sha256": mapping.source_binding_sha256,
            }
            sources.append({**{k: source[k] for k in (
                "source_uid", "tenant_uid", "workspace_uid", "source_id",
            )}, "source_hex": canonical(source).hex()})
            contracts.append({
                "format": "ontology-source-contract-v1",
                "mapping": mapping.model_dump(mode="json"), "mapping_hash": material.mapping_hash,
                "source_manifest": material.source_manifest,
                "source_manifest_hash": material.source_manifest_hash,
                "catalog_source_bundle_hash": self.bundle_hash(),
            })
            materials.append(material)
        require(set(definitions) == set(catalog_definitions)
                and any(m.mapping.source_uid == first.mapping.source_uid for m in materials),
                "initial-definition-mapping-incomplete")
        require(sorted(canonical(c) for c in contracts)
                == sorted(canonical(c) for c in descriptor.source_wide_contracts),
                "initial-source-contract-mismatch")
        formats = descriptor.format_rows()
        from managed_contracts import RECORD_FORMAT
        active_format = next(f for f in formats if f["format_id"] == RECORD_FORMAT)
        format_document = decode(bytes.fromhex(active_format["format_hex"]))
        require(active_format["format_hash"] == self.reader.format_hash
                and format_document["codec_fingerprint"] == CODEC_FINGERPRINT,
                "initial-format-fingerprint-mismatch")
        raw_document = canonical(document, 786432)
        return {
            **descriptor.model_dump(mode="json"),
            "catalog_id": document["catalog_id"], "catalog_version": document["catalog_version"],
            "document_hex": raw_document.hex(),
            "document_hash": hashlib.sha256(raw_document).hexdigest(),
            "source_manifest_hash": self.bundle_hash(),
            "mapping_hash": digest("mapping", {
                "source_mappings": sorted(m.mapping_hash for m in materials),
                "codec_fingerprint": CODEC_FINGERPRINT,
            }),
            "format_rows": formats, "source_rows": sources,
            "definitions": [{"definition_uid": uid, "kind": kind, "definition_id": logical}
                            for (kind, logical), uid in sorted(definitions.items())],
            "contract_rows": [{
                "contract_uid": c["mapping"]["contract_uid"],
                "source_uid": c["mapping"]["source_uid"], "contract_hex": canonical(c).hex(),
            } for c in contracts],
        }
