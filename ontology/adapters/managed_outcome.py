"""Independent target readback proof for operation-specific authority outcomes."""

import base64
import hashlib

from adapters.managed_reader import rows
from managed_authority import TargetProof
from managed_canonical import canonical, decode, digest, require
from managed_contracts import CatalogRecord
from managed_capture_inputs import prepared_dataset
from managed_import import ACTUAL_CAPTURE_ADMISSION, prepare_dataset


class SqlOutcomeVerifier:
    def __init__(self, *, binding, float64_verifiers=None,
                 capture_admission=ACTUAL_CAPTURE_ADMISSION):
        self.binding = binding
        self.float64_verifiers = dict(float64_verifiers or {})
        self.capture_admission = capture_admission

    def _dataset(self, intent, retained_objects):
        proposed = prepared_dataset(intent.proposed, retained_objects)
        actual = prepare_dataset(
            raw_manifest=base64.b64decode(proposed.raw_manifest_base64, validate=True),
            captures={k: base64.b64decode(v, validate=True)
                      for k, v in proposed.raw_captures_base64.items()},
            mapping=proposed.mapping, admission=self.capture_admission,
            float64_verifier=self.float64_verifiers.get(proposed.mapping.source_uid))
        require(actual.model_dump(mode="json") == proposed.model_dump(mode="json"),
                "prepared-import-mismatch", 503)
        return proposed

    async def current(self, *, subject, operation, target, binding, binding_reference,
                      witness_human, budget):
        qualified = await self.binding.open(
            subject, operation, witness_human=witness_human, budget=budget)
        try:
            require(qualified.binding_reference == binding_reference,
                    "operation-binding-mismatch", 503)
            from managed_schema import SCHEMA_INVENTORY_SQL
            inventory = await rows(qualified.session, SCHEMA_INVENTORY_SQL)
            require(len(inventory) == 1 and hashlib.sha256(
                inventory[0]["inventory_json"].encode("utf-8")).hexdigest()
                    == binding.target_schema_fingerprint, "target-schema-unqualified", 503)
            absent = await rows(qualified.session,
                "SELECT singleton FROM ontology_i2.StoreState WITH(UPDLOCK,HOLDLOCK)")
            if not absent:
                require(operation == "ontology.import-dataset"
                        and target.get("initialize_empty_store") is True
                        and binding.initialization_descriptor_hash is not None,
                        "store-uninitialized", 503)
            else:
                state = await qualified.reader.state(qualified.session)
                require(state["store_generation"] == str(binding.store_generation),
                        "generation-conflict", 503)
        finally:
            await qualified.session.rollback_and_close()

    async def verify(self, *, prepared, intent, retained_objects=None,
                     witness_human, budget) -> TargetProof:
        # A NEW qualified human identity/OBO session, not the writer's returned
        # boolean, result row, retained connection or cached read snapshot.
        qualified = await self.binding.open(
            intent.subject, intent.operation, witness_human=witness_human, budget=budget)
        session, reader = qualified.session, qualified.reader
        try:
            require(qualified.operation == intent.operation
                    and qualified.binding_reference == prepared.binding_reference,
                    "operation-binding-mismatch", 503)
            found = await rows(session,
                "SELECT r.store_generation,r.request_hash,r.receipt_hash,"
                "CASE WHEN DATALENGTH(r.receipt_bytes)<=1048576 THEN r.receipt_bytes END AS receipt_bytes,"
                "c.change_seq,c.change_hash,c.previous_audit_hash,c.audit_hash,"
                "CASE WHEN DATALENGTH(c.envelope)<=1048576 THEN c.envelope END AS envelope "
                "FROM ontology_i2.MutationReceipt r JOIN ontology_i2.ChangeSet c ON c.request_id=r.request_id "
                "WHERE r.request_id=?", (intent.request_uuid,), capacity=2097152)
            require(len(found) == 1, "outcome-unknown", 503)
            row = found[0]
            require(type(row["receipt_bytes"]) is bytes and type(row["envelope"]) is bytes,
                    "outcome-unknown", 503)
            receipt, envelope = decode(row["receipt_bytes"]), decode(row["envelope"])
            require(row["store_generation"] == intent.expected.store_generation
                    and row["request_hash"] == intent.request_hash()
                    and receipt["request_hash"] == intent.request_hash()
                    and receipt["request_uuid"] == intent.request_uuid
                    and receipt["intent_hash"] == prepared.intent_hash
                    and receipt["intent_reference"] == prepared.reference
                    and receipt["binding_reference"] == prepared.binding_reference
                    and receipt["subject"] == {
                        "tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid,
                    } and receipt["operation"] == intent.operation and receipt["target"] == intent.target
                    and row["change_seq"] == receipt["change_seq"] == intent.expected.checkpoint + 1
                    and digest("record-content", receipt) == row["receipt_hash"]
                    and digest("record-content", envelope) == row["change_hash"]
                    and envelope["authority_intent_hash"] == prepared.intent_hash
                    and envelope["authority_intent_reference"] == prepared.reference
                    and envelope["actor_ref"] == intent.subject.actor_ref
                    and envelope["request_id"] == intent.request_uuid
                    and envelope["request_hash"] == intent.request_hash()
                    and envelope["operation"] == intent.operation
                    and envelope["changes"] == receipt["changes"],
                    "outcome-unknown", 503)
            require(digest("record-content", {
                "format": "ontology-managed-audit-v1", "previous": row["previous_audit_hash"],
                "change_hash": row["change_hash"], "sequence": row["change_seq"],
            }) == row["audit_hash"], "outcome-unknown", 503)
            proof_bytes = [row["envelope"]]
            # Reconciliation can occur after later acknowledged changes. Read
            # exact retained immutable revisions at CURRENT health, not an
            # invented historical snapshot/continuation-retention guarantee.
            selection = await reader.selection(session, {}, None)
            require(selection.stamp.store_generation == intent.expected.store_generation
                    and selection.stamp.checkpoint >= row["change_seq"], "outcome-unknown", 503)
            if intent.operation != "ontology.import-dataset":
                saved = CatalogRecord.model_validate(receipt["saved_result"])
                actual = await reader.catalog(session, {
                    "catalog_id": saved.catalog_id, "catalog_version": saved.catalog_version,
                    "revision": saved.revision,
                })
                require(actual.document_hash == saved.document_hash
                        and actual.mapping_hash == saved.mapping_hash
                        and actual.source_manifest_hash == saved.source_manifest_hash
                        and canonical(actual.catalog) == canonical(saved.catalog),
                        "outcome-unknown", 503)
                proof_bytes.append(canonical(actual.catalog))
                if intent.operation == "ontology.save-catalog":
                    require(actual.catalog == intent.proposed["catalog"], "outcome-unknown", 503)
                else:
                    source = await reader.catalog(session, {
                        "catalog_id": intent.proposed["source_catalog_id"],
                        "catalog_version": intent.proposed["source_version"],
                        "revision": intent.proposed["expected_source_revision"],
                    })
                    self._copy_matches(intent, source.catalog, actual.catalog)
                    proof_bytes.append(canonical(source.catalog))
            else:
                proposed = self._dataset(intent, retained_objects)
                dataset = await reader._dataset(
                    session, proposed.mapping.dataset_uid, selection.stamp.checkpoint,
                )
                expected = {r.identity_hash: r for r in proposed.records}
                require(len(dataset["members"]) == len(expected)
                        and {m["identity_hash"] for m in dataset["members"]} == set(expected)
                        and dataset["contract_uid"] == proposed.mapping.contract_uid
                        and dataset["snapshot_manifest_hash"] == proposed.source_manifest_hash
                        and dataset["mapping_hash"] == proposed.mapping_hash
                        and receipt["saved_result"]["dataset_uid"] == dataset["dataset_uid"]
                        and receipt["saved_result"]["manifest_hash"] == dataset["manifest_hash"],
                        "outcome-unknown", 503)
                proof_bytes.extend((dataset["dataset_bytes"], canonical(proposed.source_manifest)))
                by_uid = {m["record_uid"]: m for m in dataset["members"]}
                require(len(by_uid) == len(expected), "outcome-unknown", 503)
                for uid, member in by_uid.items():
                    records = await reader.records(session, {
                        "dataset_uid": proposed.mapping.dataset_uid, "revision": member["revision"],
                    }, [uid])
                    require(len(records) == 1, "outcome-unknown", 503)
                    record = records[0]
                    original = expected[member["identity_hash"]]
                    require(canonical(record.identity.model_dump(mode="json")) == canonical(original.identity)
                            and record.content_hash == member["content_hash"]
                            and all(record.payload.get(k) == v for k, v in original.content.items()),
                            "outcome-unknown", 503)
                    for direction, endpoint_hash in original.endpoint_identities.items():
                        endpoint_uid = record.endpoints.get(direction)
                        require(endpoint_uid in by_uid and by_uid[endpoint_uid]["identity_hash"] == endpoint_hash,
                                "outcome-unknown", 503)
                    expected_inputs = [(role, key) for role, key in original.input_identities]
                    observed_inputs = [(ref.role, by_uid[ref.record_uid]["identity_hash"])
                                       for ref in record.inputs if ref.record_uid in by_uid]
                    require(expected_inputs == observed_inputs and len(record.inputs) == len(expected_inputs)
                            and all(ref.revision == by_uid[ref.record_uid]["revision"]
                                    and ref.segment_no == by_uid[ref.record_uid]["segment_no"]
                                    for ref in record.inputs), "outcome-unknown", 503)
                    proof_bytes.append(canonical(record.payload))
                if "initialization" in intent.proposed:
                    initial = intent.proposed["initialization"]
                    initial_catalog = initial["initial_catalog"]
                    saved = await reader.catalog(session, {
                        "catalog_id": initial_catalog["catalog_id"],
                        "catalog_version": initial_catalog["catalog_version"], "revision": 1,
                    })
                    require(canonical(saved.catalog) == canonical(initial_catalog)
                            and saved.state == "draft", "outcome-unknown", 503)
                    proof_bytes.append(canonical(saved.catalog))
                    await self._initialization(session, initial, proof_bytes)
            require(sum(len(b) for b in proof_bytes) <= 8388608, "capacity-exceeded", 503)
            proof = TargetProof(
                receipt_bytes=row["receipt_bytes"], content_bytes=tuple(proof_bytes),
                serialization_reference=prepared.reference,
            )
        finally:
            await session.rollback_and_close()
        return proof

    @staticmethod
    def _copy_matches(intent, source, actual):
        expected = decode(canonical(source))
        body = intent.proposed
        expected.update(catalog_id=intent.target["catalog_id"],
                        catalog_version=body["catalog_version"],
                        name=body["name"], description=body["description"])
        expected["governance"].update(
            status="draft", reviewed_by=None, reviewed_at=None, published_at=None,
            change_summary=body["change_summary"])
        require(expected == actual, "outcome-unknown", 503)

    async def _initialization(self, session, initial, proof_bytes):
        from managed_initialization import InitializationDescriptor, SCHEMA_INVENTORY_SQL
        from managed_schema import PRESERVED_GUARD_SQL

        descriptor = InitializationDescriptor.model_validate(initial)
        await session.execute("DECLARE @initial nvarchar(max)=?;\n" + PRESERVED_GUARD_SQL,
                              (canonical(initial).decode("utf-8"),), max_rows=0, max_bytes=1024)
        state = await rows(session,
            "SELECT last_change FROM ontology_i2.StoreState WITH(UPDLOCK,HOLDLOCK)")
        require(len(state) == 1 and state[0]["last_change"] == 1, "outcome-unknown", 503)
        inventory = await rows(session, SCHEMA_INVENTORY_SQL)
        require(len(inventory) == 1 and hashlib.sha256(
            inventory[0]["inventory_json"].encode("utf-8")).hexdigest()
                == descriptor.physical_schema_fingerprint, "outcome-unknown", 503)
        formats = await rows(session,
            "SELECT format_id,CASE WHEN DATALENGTH(format_bytes)<=1048576 THEN format_bytes END "
            "AS format_bytes,format_hash FROM ontology_i2.FormatRegistry ORDER BY format_id",
            maximum=16, capacity=8388608)
        expected_formats = descriptor.format_rows()
        require({(f["format_id"], f["format_hash"], f["format_bytes"].hex()) for f in formats}
                == {(f["format_id"], f["format_hash"], f["format_hex"]) for f in expected_formats},
                "outcome-unknown", 503)
        contracts = await rows(session,
            "SELECT CASE WHEN DATALENGTH(contract_bytes)<=1048576 THEN contract_bytes END AS contract_bytes "
            "FROM ontology_i2.RecordContract WHERE version_uid=? AND catalog_revision=1",
            (descriptor.version_uid,), maximum=64, capacity=8388608)
        require(sorted(c["contract_bytes"] for c in contracts)
                == sorted(canonical(c) for c in descriptor.source_wide_contracts),
                "outcome-unknown", 503)
        sources = await rows(session,
            "SELECT source_uid,tenant_uid,workspace_uid,source_id,"
            "CASE WHEN DATALENGTH(source_bytes)<=1048576 THEN source_bytes END AS source_bytes "
            "FROM ontology_i2.SourceIdentity", maximum=64, capacity=8388608)
        expected_sources, expected_definitions = {}, set()
        for contract in descriptor.source_wide_contracts:
            mapping = contract["mapping"]
            source = {key: mapping[key] for key in (
                "source_uid", "tenant_uid", "workspace_uid", "source_id", "registry_id",
                "registry_revision", "physical_item_evidence_reference", "source_binding_sha256")}
            require(source["source_uid"] not in expected_sources, "outcome-unknown", 503)
            expected_sources[source["source_uid"]] = source
            for obj in mapping["objects"]:
                if obj["disposition"] == "included" and obj["kind"] != "evidence":
                    expected_definitions.add((obj["definition_uid"], obj["kind"], obj["definition_id"]))
        require(len(sources) == len(expected_sources) and all(
            row["source_uid"] in expected_sources
            and all(row[k] == expected_sources[row["source_uid"]][k]
                    for k in ("tenant_uid", "workspace_uid", "source_id"))
            and row["source_bytes"] == canonical(expected_sources[row["source_uid"]])
            for row in sources), "outcome-unknown", 503)
        definitions = await rows(session,
            "SELECT definition_uid,kind,definition_id FROM ontology_i2.DefinitionIdentity WHERE catalog_uid=?",
            (descriptor.catalog_uid,), maximum=4096, capacity=1048576)
        require(len(definitions) == len(expected_definitions)
                and {(d["definition_uid"], d["kind"], d["definition_id"]) for d in definitions}
                == expected_definitions, "outcome-unknown", 503)
        proof_bytes.append(canonical({
            "format": "ontology-managed-initialization-readback-v3",
            "descriptor_hash": digest("request", initial),
            "schema_sha256": descriptor.physical_schema_fingerprint,
            "preserved_tables": initial["preserved_tables"],
            "sources": [expected_sources[k] for k in sorted(expected_sources)],
            "definitions": [list(value) for value in sorted(expected_definitions)],
            "formats": expected_formats,
        }, 8388608))
        proof_bytes.extend(c["contract_bytes"] for c in contracts)

    def verify_retained(self, *, raw, prepared, intent, retained_objects):
        """Pure full-frontier verification of the signed immutable outcome."""
        value = decode(raw, 8388608)
        require(set(value) == {"format", "receipt_base64", "content_base64", "serialization_reference"}
                and value["format"] == "af2-ontology-target-proof-1"
                and value["serialization_reference"] == prepared.reference,
                "outcome-proof-invalid", 503)
        receipt = decode(base64.b64decode(value["receipt_base64"], validate=True))
        contents = [base64.b64decode(b, validate=True) for b in value["content_base64"]]
        require(receipt["request_uuid"] == intent.request_uuid
                and receipt["request_hash"] == intent.request_hash()
                and receipt["intent_hash"] == prepared.intent_hash
                and receipt["intent_reference"] == prepared.reference
                and receipt["binding_reference"] == prepared.binding_reference
                and receipt["store_generation"] == intent.expected.store_generation
                and receipt["change_seq"] == intent.expected.checkpoint + 1
                and receipt["operation"] == intent.operation and receipt["target"] == intent.target
                and receipt["subject"] == {"tenant_id": intent.subject.tenant_id, "oid": intent.subject.oid}
                and bool(contents), "outcome-proof-invalid", 503)
        envelope = decode(contents[0])
        require(envelope["request_id"] == intent.request_uuid
                and envelope["request_hash"] == intent.request_hash()
                and envelope["authority_intent_hash"] == prepared.intent_hash
                and envelope["changes"] == receipt["changes"], "outcome-proof-invalid", 503)
        if intent.operation != "ontology.import-dataset":
            require(len(contents) == (2 if intent.operation == "ontology.save-catalog" else 3),
                    "outcome-proof-invalid", 503)
            saved = CatalogRecord.model_validate(receipt["saved_result"])
            actual = decode(contents[1])
            require(actual == saved.catalog
                    and hashlib.sha256(contents[1]).hexdigest() == saved.document_hash,
                    "outcome-proof-invalid", 503)
            if intent.operation == "ontology.save-catalog":
                require(actual == intent.proposed["catalog"], "outcome-proof-invalid", 503)
            else:
                self._copy_matches(intent, decode(contents[2]), actual)
            return
        proposed = self._dataset(intent, retained_objects)
        dataset, source_manifest = decode(contents[1]), decode(contents[2])
        expected = {r.identity_hash: r for r in proposed.records}
        members = {m["record_uid"]: m for m in dataset["members"]}
        require(len(members) == len(expected)
                and {m["identity_hash"] for m in members.values()} == set(expected)
                and source_manifest == proposed.source_manifest
                and dataset["contract_uid"] == proposed.mapping.contract_uid
                and dataset["dataset_uid"] == proposed.mapping.dataset_uid
                and dataset["snapshot_manifest_hash"] == proposed.source_manifest_hash
                and digest("dataset-manifest", dataset) == receipt["saved_result"]["manifest_hash"],
                "outcome-proof-invalid", 503)
        require(len(contents) >= 3 + len(members), "outcome-proof-invalid", 503)
        for member, payload_raw in zip(members.values(), contents[3:3 + len(members)]):
            payload = decode(payload_raw)
            original = expected[member["identity_hash"]]
            require(digest("record-content", payload) == member["content_hash"]
                    and all(payload.get(k) == v for k, v in original.content.items()),
                    "outcome-proof-invalid", 503)
            require({d: members[uid]["identity_hash"] for d, uid in payload["endpoints"].items()}
                    == original.endpoint_identities
                    and [(r["role"], members[r["record_uid"]]["identity_hash"]) for r in payload["inputs"]]
                    == original.input_identities
                    and all(r["revision"] == members[r["record_uid"]]["revision"]
                            and r["segment_no"] == members[r["record_uid"]]["segment_no"]
                            for r in payload["inputs"]), "outcome-proof-invalid", 503)
        trailing = contents[3 + len(members):]
        if "initialization" in intent.proposed:
            initial = intent.proposed["initialization"]
            require(len(trailing) >= 2 and decode(trailing[0]) == initial["initial_catalog"]
                    and sorted(trailing[2:]) == sorted(
                        canonical(c) for c in initial["source_wide_contracts"]),
                    "outcome-proof-invalid", 503)
            readback = decode(trailing[1], 8388608)
            from managed_initialization import InitializationDescriptor
            descriptor = InitializationDescriptor.model_validate(initial)
            sources, definitions = {}, set()
            for contract in initial["source_wide_contracts"]:
                mapping = contract["mapping"]
                sources[mapping["source_uid"]] = {key: mapping[key] for key in (
                    "source_uid", "tenant_uid", "workspace_uid", "source_id", "registry_id",
                    "registry_revision", "physical_item_evidence_reference", "source_binding_sha256")}
                for obj in mapping["objects"]:
                    if obj["disposition"] == "included" and obj["kind"] != "evidence":
                        definitions.add((obj["definition_uid"], obj["kind"], obj["definition_id"]))
            require(readback == {
                "format": "ontology-managed-initialization-readback-v3",
                "descriptor_hash": digest("request", initial),
                "schema_sha256": descriptor.physical_schema_fingerprint,
                "preserved_tables": initial["preserved_tables"],
                "sources": [sources[k] for k in sorted(sources)],
                "definitions": [list(value) for value in sorted(definitions)],
                "formats": descriptor.format_rows(),
            }, "outcome-proof-invalid", 503)
        else:
            require(not trailing, "outcome-proof-invalid", 503)


class SqlAbortVerifier:
    """Independent supervisor query PLUS target serialization; never a dict permit."""

    def __init__(self, *, binding, worker_client, native_fingerprint):
        self.binding, self.worker_client = binding, worker_client
        self.native_fingerprint = native_fingerprint

    async def verify(self, *, prepared, intent, worker_reference, witness_human, budget):
        worker = await self.worker_client.termination(
            prepared=prepared, intent=intent, worker_reference=worker_reference,
            witness_human=witness_human, budget=budget)
        qualified = await self.binding.open(
            intent.subject, intent.operation, witness_human=witness_human, budget=budget)
        session = qualified.session
        try:
            require(qualified.binding_reference == prepared.binding_reference,
                    "operation-binding-mismatch", 503)
            await session.execute(
                "DECLARE @r int; EXEC @r=sys.sp_getapplock @Resource=?,@LockMode='Exclusive',"
                "@LockOwner='Transaction',@LockTimeout=15000; "
                "IF @r<0 THROW 51063,'managed-request-lock-unavailable',1;",
                ("ontology-managed:" + intent.request_uuid,), max_rows=0, max_bytes=1024)
            receipts = await rows(session,
                "SELECT request_id FROM ontology_i2.MutationReceipt WHERE request_id=?",
                (intent.request_uuid,))
            state = await rows(session,
                "SELECT store_generation,last_change FROM ontology_i2.StoreState WITH(UPDLOCK,HOLDLOCK)")
            require(not receipts and (
                (not state and "initialization" in intent.proposed and intent.expected.checkpoint == 0)
                or (len(state) == 1 and state[0]["store_generation"] == intent.expected.store_generation
                    and state[0]["last_change"] == intent.expected.checkpoint)),
                "outcome-unknown", 503)
            again = await self.worker_client.termination(
                prepared=prepared, intent=intent, worker_reference=worker_reference,
                witness_human=witness_human, budget=budget)
            require(again == worker, "outcome-unknown", 503)
            raw = canonical({
                "format": "af2-ontology-abort-proof-1", "request_uuid": intent.request_uuid,
                "request_hash": intent.request_hash(), "intent_hash": prepared.intent_hash,
                "prepared_reference": prepared.reference, "binding_reference": prepared.binding_reference,
                "store_generation": intent.expected.store_generation,
                "checkpoint": intent.expected.checkpoint, "worker": worker,
                "serialization_resource": "ontology-managed:" + intent.request_uuid,
                "receipt_absent": True, "target_unchanged_under_lock": True,
            })
            self.verify_retained(raw=raw, prepared=prepared, intent=intent)
        finally:
            await session.rollback_and_close()
        return raw

    def verify_retained(self, *, raw, prepared, intent):
        value = decode(raw)
        worker = value["worker"]
        require(value["format"] == "af2-ontology-abort-proof-1"
                and value["request_uuid"] == intent.request_uuid
                and value["request_hash"] == intent.request_hash()
                and value["intent_hash"] == prepared.intent_hash
                and value["prepared_reference"] == prepared.reference
                and value["binding_reference"] == prepared.binding_reference
                and value["store_generation"] == intent.expected.store_generation
                and value["checkpoint"] == intent.expected.checkpoint
                and value["serialization_resource"] == "ontology-managed:" + intent.request_uuid
                and value["receipt_absent"] is True and value["target_unchanged_under_lock"] is True
                and worker["format"] == "managed-native-worker-termination-v1"
                and worker["native_fingerprint"] == self.native_fingerprint
                and worker["tenant_id"] == intent.subject.tenant_id and worker["oid"] == intent.subject.oid
                and worker["request_uuid"] == intent.request_uuid
                and worker["intent_hash"] == prepared.intent_hash
                and worker["binding_reference"] == prepared.binding_reference
                and worker["prepared_reference"] == prepared.reference
                and worker["native_jobs_complete"] is True and worker["connection_closed"] is True
                and worker["closure"]["commit_dispatched"] is False
                and worker["closure"]["worker_closed"] is True
                and type(worker["closure"]["transaction_count"]) is int
                and worker["closure"]["transaction_count"] == 0
                and type(worker["closure"]["transaction_state"]) is int
                and worker["closure"]["transaction_state"] == 0,
                "outcome-proof-invalid", 503)
