// Actual captured business values plus explicitly modeled wire metadata.
// The shared catalog is reused unchanged for definition/form presentation. This
// fixture is NOT evidence that a managed store has imported those definitions,
// qualified these DTOs, admitted a caller or populated any dataset.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { capturedObject } from "./wire.fixture";
import type { CapturedCell, CapturedRow } from "./wire.fixture";

type Json = any;
export const uid = (n: number) => `00000000-0000-4000-8000-${n.toString(16).padStart(12, "0")}`;
export const origin = "https://127.0.0.1:8772";
export const source = uid(20), dataset = uid(21), contractUid = uid(22), snapshot = uid(23);
export const sourceHash = "2e655716e90a1dffbb3f2f230c7ed7b4f5d7bca4bd5155f0ad82888f2ff913f7";
// Test-only wire digest slots; never represented as hashes of imported content.
export const mappingHash = "b".repeat(64), contentHash = "c".repeat(64);
export const generation = uid(24);
export const stamp = { store_generation: generation, checkpoint: 17 };
export const completeness = {
  status: "baseline-only", gaps: ["Earlier source changes unavailable; capture was sequential, not atomic."],
};
export const catalog = JSON.parse(readFileSync(new URL(
  "../../../contracts/fixtures/supply-chain.catalog.json", import.meta.url,
), "utf8"));
export const schemaBytes = readFileSync(new URL("../../../contracts/catalog.schema.json", import.meta.url));
export const schema = JSON.parse(schemaBytes.toString("utf8"));
export const catalogId = catalog.catalog_id as string;
export const version = catalog.catalog_version as string;
export const head = `/catalogs/${catalogId}/versions/${version}`;
export const config = {
  tenant_id: uid(1), client_id: uid(2), api_scope: `api://${uid(3)}/access_as_user`,
  authority: `https://login.microsoftonline.us/${uid(1)}`,
  redirect_uri: `${origin}/auth/redirect`,
};
export const capability = {
  catalogs: [{ catalog_id: catalogId, name: catalog.name, can_edit: true }],
  features: ["managed-records", "catalog-drafts", "history"], stamp,
};
export const schemaReply = {
  schema, schema_sha256: createHash("sha256").update(schemaBytes).digest("hex"),
};
export const coverage = [{
  source_uid: source, disposition: "included", reference: "dbo.qm_gold_exposure_evidence",
  reason: "Modeled caller-visible response from captured synthetic rows; not hosted access proof.",
}];

export function collection(items: Json[], cursor: string | null = null) {
  return { stamp: structuredClone(stamp), items: structuredClone(items), next_cursor: cursor,
    history: structuredClone(completeness), coverage: structuredClone(coverage) };
}

export function catalogReply(revision = 1, document: Json = catalog) {
  const observed = capturedObject("qm_gold_exposure_evidence");
  return {
    catalog_id: document.catalog_id, catalog_version: document.catalog_version, revision, state: "draft",
    document_hash: createHash("sha256").update(JSON.stringify(document)).digest("hex"),
    source_manifest_hash: sourceHash, mapping_hash: mappingHash,
    catalog: structuredClone(document), stamp: structuredClone(stamp), coverage: structuredClone(coverage),
    datasets: [{
      dataset_uid: dataset, source_uid: source, catalog_revision: revision,
      catalog_id: document.catalog_id, catalog_version: document.catalog_version,
      contract_uid: contractUid, snapshot_uid: snapshot, snapshot_manifest_hash: sourceHash,
      manifest_hash: contentHash, mapping_hash: mappingHash, history: structuredClone(completeness),
      context: {
        disclosure: "available", source_as_of: "2026-12-01", dataset_version: "quartermaster-starter-v1",
        calculation_version: "direct-dependency-v1",
        capture_started_at: observed.observed_at_utc, capture_completed_at: observed.observed_at_utc,
        capture_consistency: "sequential-not-atomic",
        objects: [{
          source_object: "dbo.qm_gold_exposure_evidence", source_as_of: "2026-12-01",
          dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
          captured_at: observed.observed_at_utc,
        }],
      },
      // Do not leak the operator's 123-row/global counts to a scoped caller.
      reconciliation: {
        scope: "current-admission", count_scope: "caller-visible", disclosure: "withheld",
        source_rows: null, captured_rows: null, accepted_source_rows: null, rejected_source_rows: null,
        membership_records: null, managed_records: null, entity_records: null, relationship_records: null,
        evidence_records: null, reused_revisions: null, appended_revisions: null, by_definition: null,
      },
    }],
  };
}

function typed(cell: CapturedCell): Json {
  if (cell.type === "str") return { t: "string", v: cell.value };
  if (cell.type === "int") return { t: "integer", v: cell.value };
  if (cell.type === "bool") return { t: "boolean", v: cell.value };
  if (cell.type === "date") return { t: "date", v: cell.value };
  if (cell.type === "null") return { t: "null" };
  // Never infer float admission or convert a capture string to JS Number.
  throw new Error("Typed capture requires an independently supplied qualified representation");
}

export function findRow(object: string, key: string, value: string): CapturedRow {
  const row = capturedObject(object).rows.find(item => item[key]?.value === value);
  if (!row) throw new Error("Test requested an uncaptured source row");
  return row;
}

export function recordFrom(
  object: string, row: CapturedRow, key: string[], recordUid: string,
  kind: "entity" | "relationship" | "evidence" = "entity",
  definitionUid: string | null = uid(30), evidenceKind: string | null = null,
  qualifiedAttributes: Record<string, Json> = {},
) {
  const observed = capturedObject(object);
  const ordered = key.map(name => ({ name, value: typed(row[name]) }));
  const properties = Object.fromEntries(Object.entries(row).map(([name, cell]) => [
    name, cell.type === "float" ? qualifiedAttributes[name] ?? (() => {
      throw new Error("Float has no qualified bit representation");
    })() : typed(cell),
  ]));
  return {
    record_uid: recordUid, revision: 1, dataset_uid: dataset, contract_uid: contractUid,
    catalog_revision: 1, content_hash: contentHash,
    identity: { source_uid: source, kind, definition_uid: definitionUid,
      evidence_kind: evidenceKind, key: ordered },
    payload: {
      properties, mapping_hash: mappingHash,
      source_record: {
        context: { schema: "dbo", object, snapshot: row.AsOfDate.value,
          observed_at_utc: observed.observed_at_utc, capture_sha256: observed.capture_sha256 },
        key: structuredClone(ordered),
      },
      source_as_of: { known: true, value: typed(row.AsOfDate) },
    },
    endpoints: {} as Record<string, string>,
    inputs: [] as { record_uid: string; revision: number; segment_no: number; role: string }[],
    history: structuredClone(completeness),
  };
}

export function programRecord(programId: string, id = uid(40)) {
  return recordFrom("qm_silver_program", findRow("qm_silver_program", "ProgramId", programId),
    ["ProgramId"], id, "entity", uid(31));
}

export function floatRecords() {
  const proof = JSON.parse(readFileSync(new URL(
    "../../../contracts/fixtures/managed-business/actual-float64-provenance.json", import.meta.url,
  ), "utf8"));
  return proof.values.map((value: { SupplierId: string; captured_hex: string; bits: string }, index: number) => {
    const row = findRow("qm_silver_supplier", "SupplierId", value.SupplierId);
    if (row.RiskScore.value !== value.captured_hex)
      throw new Error("Float proof does not identify this exact captured value");
    const record = recordFrom("qm_silver_supplier", row, ["SupplierId"], uid(50 + index),
      "entity", uid(32), null, { RiskScore: { t: "float64", bits: value.bits } });
    Object.assign(record.payload, {
      float_attribute_provenance: {
        column: proof.column, descriptor: proof.descriptor, fidelity_proof_sha256: proof.proof_sha256,
        note: "UI rendering of a modeled qualified-attribute response, not a store-admission test.",
      },
    });
    return record;
  });
}

export function materialEvidence() {
  const row = findRow("qm_gold_material_readiness_evidence", "DemandId", "DEMO-DEMAND-004");
  const evidence = recordFrom("qm_gold_material_readiness_evidence", row, ["DemandId"], uid(70),
    "evidence", null, "material-readiness");
  // This is the actual nested InventoryEvidence reference, not an inferred join.
  const nested = JSON.parse(row.InventoryEvidence.value as string)[0];
  const allocation = recordFrom("qm_silver_inventory_allocation",
    findRow("qm_silver_inventory_allocation", "InventoryAllocationId", nested.allocation_id),
    ["InventoryAllocationId"], uid(71), "entity", uid(33));
  evidence.inputs = [{
    record_uid: allocation.record_uid, revision: allocation.revision, segment_no: 1,
    role: "captured inventory allocation",
  }];
  return { evidence, allocation };
}

export function requestStatus(requestId: string, status: "pending" | "unknown" | "committed" | "aborted",
  operation = "ontology.save-catalog", revision = 2, destinationVersion = version) {
  return {
    request_uuid: requestId, status, operation,
    result: status === "committed" ? { catalog_id: catalogId, catalog_version: destinationVersion, revision } : null,
    authority_reference: status === "committed" || status === "aborted" ? "test-authority-outcome-reference" : null,
  };
}
