import schemaText from "../../../contracts/catalog.schema.json?raw";
import type { CatalogSchema } from "../api";
import { matchesCatalogSchema } from "../pilot/api";
import type { WebConfig } from "../pilot/api";
import { ManagedFailure } from "./model";
import type { CollectionPage, Coverage, DraftIntent, HistoryEntry, HistorySelection, ManagedService, Metadata, RecordDetail, RecordReference, RecordSelection, RecordSummary } from "./model";
import { array, counter, demand, guid, hash, keys, literal, managedRequest, metadata, nullableText, object, parseManagedJson, text, typed, typedFields } from "./protocol";

type Stamp = { generation: string; checkpoint: number };
type WireRecord = ReturnType<typeof decodeRecord>;
const part = encodeURIComponent;
const catalogPath = (id: string, version: string) => `/catalogs/${part(id)}/versions/${part(version)}`;
function stamp(value: unknown): Stamp {
  const v = keys(value, ["store_generation", "checkpoint"]);
  return { generation: guid(v.store_generation), checkpoint: counter(v.checkpoint, 0) };
}
function completeness(value: unknown) {
  const v = keys(value, ["status", "gaps"]);
  return { status: literal(v.status, ["complete", "partial", "baseline-only", "unavailable"]),
    gaps: array(v.gaps, item => text(item), 20) };
}
function coverageRows(value: unknown) {
  return array(value, item => {
    const v = keys(item, ["source_uid", "disposition", "reference", "reason"]);
    return { source_uid: v.source_uid === null ? null : guid(v.source_uid),
      disposition: literal(v.disposition, ["included", "excluded", "blocked"]),
      reference: text(v.reference), reason: text(v.reason) };
  }, 64);
}
function coverage(value: unknown, history?: unknown, reconciliation: Metadata = null): Coverage {
  const rows = coverageRows(value);
  const past = history === undefined ? { status: "unavailable", gaps: ["History completeness not supplied in this context."] } : completeness(history);
  return { status: past.status, gaps: [...past.gaps, ...rows.filter(row => row.disposition !== "included")
    .map(row => `${row.disposition}: ${row.reference} — ${row.reason}`)],
  reconciliation: { returned_coverage: metadata(rows), reconciliation } };
}
function datasetContext(value: unknown) {
  const v = keys(value, ["disclosure", "source_as_of", "dataset_version", "calculation_version", "capture_started_at",
    "capture_completed_at", "capture_consistency", "objects"]);
  const disclosure = literal(v.disclosure, ["available", "withheld", "unavailable"]);
  for (const field of ["source_as_of", "dataset_version", "calculation_version", "capture_started_at", "capture_completed_at"]) {
    nullableText(v[field]);
    if (disclosure !== "available") demand(v[field] === null);
  }
  literal(v.capture_consistency, ["sequential-not-atomic", "unavailable"]);
  if (v.objects !== null) array(v.objects, item => {
    const obj = keys(item, ["source_object", "source_as_of", "dataset_version", "calculation_version", "captured_at"]);
    text(obj.source_object);
    for (const field of ["source_as_of", "dataset_version", "calculation_version", "captured_at"]) nullableText(obj[field]);
    return obj;
  }, 64);
  if (disclosure !== "available") demand(v.objects === null);
  return v;
}
function reconciliation(value: unknown) {
  const counts = ["source_rows", "captured_rows", "accepted_source_rows", "rejected_source_rows", "membership_records",
    "managed_records", "entity_records", "relationship_records",
    "evidence_records", "reused_revisions", "appended_revisions"] as const;
  const v = keys(value, ["scope", "count_scope", "disclosure", ...counts, "by_definition"]);
  demand(v.scope === "current-admission");
  literal(v.count_scope, ["caller-visible", "admitted-whole-dataset"]);
  const disclosure = literal(v.disclosure, ["available", "withheld", "unavailable"]);
  for (const field of counts) {
    if (v[field] !== null) counter(v[field], 0);
    if (disclosure !== "available") demand(v[field] === null);
  }
  if (v.by_definition !== null) array(v.by_definition, item => {
    const row = keys(item, ["source_object", "kind", "definition_uid", "evidence_kind", "source_rows",
      "captured_rows", "accepted_source_rows", "rejected_source_rows", "managed_records",
      "reused_revisions", "appended_revisions"]);
    text(row.source_object); literal(row.kind, ["entity", "relationship", "evidence"]);
    if (row.definition_uid !== null) guid(row.definition_uid);
    nullableText(row.evidence_kind);
    for (const field of ["source_rows", "captured_rows", "accepted_source_rows", "rejected_source_rows",
      "managed_records", "reused_revisions", "appended_revisions"]) {
      if (row[field] !== null) counter(row[field], 0);
    }
    return row;
  });
  if (disclosure !== "available") demand(v.by_definition === null);
  return metadata(v);
}
function decodeRecord(value: unknown) {
  const v = keys(value, ["record_uid", "revision", "dataset_uid", "contract_uid", "catalog_revision", "identity",
    "content_hash", "payload", "endpoints", "inputs", "history"]);
  const identity = keys(v.identity, ["source_uid", "kind", "definition_uid", "evidence_kind", "key"]);
  const kind = literal(identity.kind, ["entity", "relationship", "evidence"]);
  const definitionUid = identity.definition_uid === null ? null : guid(identity.definition_uid);
  const evidenceKind = nullableText(identity.evidence_kind);
  demand(kind === "evidence" ? definitionUid === null && evidenceKind !== null : definitionUid !== null && evidenceKind === null);
  const key = typedFields(identity.key, true); demand(key.length > 0);
  const endpoints = object(v.endpoints);
  demand(Object.keys(endpoints).every(direction => direction === "source" || direction === "target"));
  const endpointIds = Object.entries(endpoints).map(([direction, uid]) => ({
    direction: direction as "source" | "target", recordId: guid(uid),
  }));
  demand(kind === "relationship" ? endpointIds.length === 2 : endpointIds.length === 0);
  const inputs = array(v.inputs, item => {
    const input = keys(item, ["record_uid", "revision", "segment_no", "role"]);
    const segment = counter(input.segment_no); demand(segment <= 32);
    return { recordId: guid(input.record_uid), revision: counter(input.revision), segmentNo: segment, role: text(input.role) };
  }, 200);
  const payload = object(v.payload);
  const properties = Object.entries(object(payload.properties)).map(([name, item]) => ({ name, value: typed(item) }));
  completeness(v.history);
  return { raw: v, recordId: guid(v.record_uid), revision: counter(v.revision), datasetId: guid(v.dataset_uid),
    contractId: guid(v.contract_uid), catalogRevision: counter(v.catalog_revision), contentHash: hash(v.content_hash),
    sourceUid: guid(identity.source_uid), kind, definitionUid, evidenceKind, key, endpointIds, inputs, payload, properties };
}
function summary(record: WireRecord): RecordSummary {
  const definitionId = record.definitionUid ?? record.evidenceKind ?? "";
  return { recordId: record.recordId, revision: record.revision, label: `${record.kind}: ${definitionId}`,
    kind: record.kind, definitionId, keys: record.key };
}
function sourceContext(record: WireRecord) {
  const source = object(record.payload.source_record);
  const context = object(source.context);
  return { source, context };
}
function rawString(value: unknown): string | null { return typeof value === "string" ? value : null; }
function detail(record: WireRecord, endpoints: RecordDetail["endpoints"]): RecordDetail {
  const { source, context } = sourceContext(record);
  const asOf = record.payload.source_as_of === undefined ? null : object(record.payload.source_as_of);
  const validity = record.payload.validity === undefined ? null : object(record.payload.validity);
  return { ...summary(record), properties: record.properties,
    sourceObject: [rawString(context.schema), rawString(context.object)].filter(value => value !== null).join(".") || "Unavailable; inspect full provenance",
    sourceKeys: typedFields(source.key, true), sourceId: record.sourceUid, datasetId: record.datasetId,
    snapshot: rawString(context.snapshot), capturedAt: rawString(context.observed_at_utc),
    effectiveAt: validity?.known === true ? rawString(validity.value) : null,
    contractId: record.contractId, catalogRevision: record.catalogRevision, mappingHash: hash(record.payload.mapping_hash),
    endpoints, evidence: record.inputs.map(input => ({
      recordId: input.recordId, revision: input.revision, label: `${input.role} / segment ${input.segmentNo}`,
    })),
    provenance: { authoritative_record: metadata(record.raw),
      source_date: asOf ? metadata(asOf) : null,
      note: "Capture times are sequential observations, not proof of atomicity or hosted OBO qualification." },
  };
}
function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value !== null && typeof value === "object") return `{${Object.entries(value).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
    .map(([name, item]) => `${JSON.stringify(name)}:${stable(item)}`).join(",")}}`;
  return JSON.stringify(value);
}
function acknowledgment(value: unknown) {
  const v = keys(value, ["catalog_id", "catalog_version", "revision"]);
  return { catalogId: text(v.catalog_id), version: text(v.catalog_version), revision: counter(v.revision) };
}
export async function loadManagedWebConfig(): Promise<WebConfig> {
  return managedRequest("/web-config", value => {
    const v = keys(value, ["tenant_id", "client_id", "api_scope", "authority", "redirect_uri"]);
    const result = { tenant_id: guid(v.tenant_id), client_id: guid(v.client_id), api_scope: text(v.api_scope),
      authority: text(v.authority), redirect_uri: text(v.redirect_uri) };
    demand(result.authority === `https://login.microsoftonline.us/${result.tenant_id}` &&
      /^api:\/\/[0-9a-f-]{36}\/access_as_user$/.test(result.api_scope) &&
      result.redirect_uri === `${window.location.origin}/auth/redirect` && window.location.protocol === "https:");
    return result;
  }, null);
}

export class ManagedClient implements ManagedService {
  private generation: string | null = null;
  private continuations = new Map<string, { resource: string; stamp: Stamp }>();
  private intents = new Map<string, DraftIntent>();
  constructor(private token: () => Promise<string>) {}
  private observe(value: Stamp) {
    if (this.generation !== null && this.generation !== value.generation) {
      this.continuations.clear();
      throw new ManagedFailure("Store generation changed. Explicit reselection required.", 409, "selection-stale", "read");
    }
    this.generation = value.generation;
  }
  async bootstrap() {
    const capabilities = await managedRequest("/capabilities", value => {
      const v = keys(value, ["catalogs", "features", "stamp"]);
      this.observe(stamp(v.stamp));
      const features = array(v.features, item => literal(item, ["managed-records", "catalog-drafts", "history"]), 3);
      demand(features.length === 3 && new Set(features).size === 3);
      const catalogs = array(v.catalogs, item => {
        const c = keys(item, ["catalog_id", "name", "can_edit"]); demand(typeof c.can_edit === "boolean");
        return { id: text(c.catalog_id), name: text(c.name), canEdit: c.can_edit };
      });
      demand(new Set(catalogs.map(item => item.id)).size === catalogs.length);
      return catalogs;
    }, this.token);
    const schema = await managedRequest("/catalog-schema", value => {
      const v = keys(value, ["schema", "schema_sha256"]);
      demand(stable(v.schema) === stable(parseManagedJson(schemaText)));
      return { value: v.schema as CatalogSchema, hash: hash(v.schema_sha256) };
    }, this.token);
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(schemaText));
    demand(schema.hash === Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join(""));
    return { schema: schema.value, catalogs: capabilities };
  }
  private async page<T>(path: string, query: URLSearchParams, cursor: string | null, limit: number,
    decode: (item: unknown) => T): Promise<CollectionPage<T>> {
    const resource = `${path}?${query}`;
    const chain = cursor === null ? null : this.continuations.get(cursor);
    if (cursor !== null && (!chain || chain.resource !== resource)) {
      throw new ManagedFailure("Cursor does not belong to this selection.", 400, "invalid-cursor", "read");
    }
    if (cursor === null) query.set("limit", String(limit)); else query.set("cursor", cursor);
    return managedRequest(`${path}?${query}`, value => {
      const v = keys(value, ["stamp", "items", "next_cursor", "history", "coverage"]);
      const current = stamp(v.stamp); this.observe(current);
      if (chain) demand(chain.stamp.generation === current.generation && chain.stamp.checkpoint === current.checkpoint);
      const items = array(v.items, decode, limit);
      const nextCursor = nullableText(v.next_cursor);
      demand(nextCursor === null || nextCursor.length > 0 && nextCursor !== cursor);
      if (nextCursor) this.continuations.set(nextCursor, { resource, stamp: current });
      return { items, nextCursor, coverage: coverage(v.coverage, v.history) };
    }, this.token);
  }
  versions(catalogId: string, cursor: string | null) {
    return this.page(`/catalogs/${part(catalogId)}/versions`, new URLSearchParams(), cursor, 50, value => {
      const v = keys(value, ["catalog_version"]);
      return { version: text(v.catalog_version) };
    });
  }
  private decodeCatalog(value: unknown, id: string, version: string, revision?: number) {
    const v = keys(value, ["catalog_id", "catalog_version", "revision", "state", "document_hash", "source_manifest_hash",
      "mapping_hash", "catalog", "datasets", "coverage", "stamp"]);
    demand(v.catalog_id === id && v.catalog_version === version && (revision === undefined || v.revision === revision));
    demand(matchesCatalogSchema(v.catalog));
    const catalog = v.catalog;
    demand(catalog.catalog_id === id && catalog.catalog_version === version);
    hash(v.document_hash); hash(v.mapping_hash);
    this.observe(stamp(v.stamp));
    const rows = coverageRows(v.coverage);
    const datasets = array(v.datasets, item => {
      const d = keys(item, ["dataset_uid", "source_uid", "catalog_revision", "catalog_id", "catalog_version",
        "contract_uid", "snapshot_uid", "snapshot_manifest_hash", "manifest_hash", "mapping_hash",
        "history", "context", "reconciliation"]);
      demand(d.catalog_id === id && d.catalog_version === version);
      counter(d.catalog_revision); guid(d.contract_uid); guid(d.snapshot_uid);
      hash(d.snapshot_manifest_hash); hash(d.manifest_hash); hash(d.mapping_hash);
      const context = datasetContext(d.context);
      return { id: guid(d.dataset_uid), sourceUid: guid(d.source_uid), snapshot: nullableText(context.source_as_of),
        context: { source_context: metadata(context), dataset_binding: metadata({
          catalog_id: d.catalog_id, catalog_version: d.catalog_version, catalog_revision: d.catalog_revision,
          contract_uid: d.contract_uid, mapping_hash: d.mapping_hash, snapshot_uid: d.snapshot_uid,
          snapshot_manifest_hash: d.snapshot_manifest_hash, manifest_hash: d.manifest_hash,
        }) }, coverage: coverage(rows, d.history, reconciliation(d.reconciliation)) };
    });
    demand(new Set(datasets.map(item => item.id)).size === datasets.length);
    const sourceIds = Array.from(new Set(datasets.map(item => item.sourceUid)));
    return { catalog, revision: counter(v.revision), sourceManifestHash: hash(v.source_manifest_hash),
      state: literal(v.state, ["draft", "published", "retired"]),
      coverage: coverage(rows), provenance: metadata(v),
      sources: sourceIds.map(sourceId => ({ id: sourceId, datasets: datasets.filter(item => item.sourceUid === sourceId) })),
    };
  }
  catalog(catalogId: string, version: string, revision?: number) {
    return managedRequest(catalogPath(catalogId, version) + (revision === undefined ? "" : `?revision=${revision}`),
      value => this.decodeCatalog(value, catalogId, version, revision), this.token);
  }
  records(selection: RecordSelection, cursor: string | null) {
    const query = new URLSearchParams({ dataset_id: selection.datasetId, kind: selection.kind });
    if (selection.definitionId) query.set("definition_id", selection.definitionId);
    return this.page(`${catalogPath(selection.catalogId, selection.version)}/records`, query, cursor, selection.limit, item => {
      const record = decodeRecord(item);
      demand(record.datasetId === selection.datasetId && record.kind === selection.kind);
      return summary(record);
    });
  }
  private readRecord(datasetId: string, recordId: string, revision?: number) {
    const query = new URLSearchParams({ dataset_id: datasetId });
    if (revision !== undefined) query.set("revision", String(revision));
    return managedRequest(`/records/${part(recordId)}?${query}`, value => {
      const record = decodeRecord(value);
      demand(record.recordId === recordId && record.datasetId === datasetId && (revision === undefined || record.revision === revision));
      return record;
    }, this.token);
  }
  async record(selection: RecordSelection, reference: RecordReference): Promise<RecordDetail> {
    const record = await this.readRecord(selection.datasetId, reference.recordId, reference.revision);
    const endpoints: RecordDetail["endpoints"][number][] = [];
    for (const endpoint of record.endpointIds) {
      const entity = await this.readRecord(selection.datasetId, endpoint.recordId);
      demand(entity.kind === "entity" && entity.sourceUid === record.sourceUid);
      endpoints.push({ direction: endpoint.direction, reference: summary(entity) });
    }
    return detail(record, endpoints);
  }
  history(selection: HistorySelection, reference: RecordReference | null, cursor: string | null): Promise<CollectionPage<HistoryEntry>> {
    const path = reference ? `/records/${part(reference.recordId)}/history` : `${catalogPath(selection.catalogId, selection.version)}/history`;
    const query = new URLSearchParams();
    if (reference) { demand(selection.datasetId); query.set("dataset_id", selection.datasetId); }
    return this.page(path, query, cursor, selection.limit, value => {
      const v = keys(value, ["revision", "recorded_at", "content_hash", "action", "actor_ref"]);
      if (v.content_hash !== null) hash(v.content_hash);
      nullableText(v.actor_ref);
      return { revision: counter(v.revision), recordedAt: text(v.recorded_at), sourceDate: null, action: text(v.action), provenance: metadata(v) };
    });
  }
  async mutate(intent: DraftIntent) {
    this.intents.set(intent.requestId, structuredClone(intent));
    const id = intent.baseline.catalog.catalog_id;
    const version = intent.operation === "save" ? intent.baseline.catalog.catalog_version : intent.destinationVersion;
    const body = intent.operation === "save" ? {
      expected_revision: intent.baseline.revision, expected_source_manifest_hash: intent.baseline.sourceManifestHash, catalog: intent.catalog,
    } : {
      source_catalog_id: id, source_version: intent.baseline.catalog.catalog_version,
      expected_source_revision: intent.baseline.revision, expected_source_manifest_hash: intent.baseline.sourceManifestHash,
      catalog_version: intent.destinationVersion, name: intent.name, description: intent.description, change_summary: intent.changeSummary,
    };
    const saved = await managedRequest(intent.operation === "save" ? catalogPath(id, version) : `/catalogs/${part(id)}/versions`,
      value => this.decodeCatalog(value, id, version, intent.operation === "save" ? intent.baseline.revision + 1 : 1), this.token,
      { method: intent.operation === "save" ? "PUT" : "POST", body, requestId: intent.requestId });
    const status = await this.requestStatus(intent.requestId);
    if (status.status !== "committed" || status.catalogId !== id || status.version !== version || status.revision !== saved.revision) {
      throw new ManagedFailure("Authoritative committed status unavailable. Mutations remain frozen.", 503, "outcome-unknown", "unknown");
    }
    return status;
  }
  requestStatus(requestId: string): ReturnType<ManagedService["requestStatus"]> {
    return managedRequest<Awaited<ReturnType<ManagedService["requestStatus"]>>>(`/requests/${part(requestId)}`, value => {
      const v = keys(value, ["request_uuid", "status", "operation", "result", "authority_reference"]);
      demand(v.request_uuid === requestId);
      const operation = literal(v.operation, ["ontology.import-dataset", "ontology.save-catalog", "ontology.copy-catalog-version"]);
      const intent = this.intents.get(requestId);
      demand(intent && operation === (intent.operation === "save" ? "ontology.save-catalog" : "ontology.copy-catalog-version"));
      const status = literal(v.status, ["pending", "unknown", "committed", "aborted"]);
      const authority = nullableText(v.authority_reference);
      if (status === "committed") {
        demand(authority);
        const result = acknowledgment(v.result);
        demand(result.catalogId === intent.baseline.catalog.catalog_id &&
          result.version === (intent.operation === "save" ? intent.baseline.catalog.catalog_version : intent.destinationVersion) &&
          result.revision === (intent.operation === "save" ? intent.baseline.revision + 1 : 1));
        return { status, ...result };
      }
      if (status === "aborted") demand(authority);
      demand(v.result === null);
      return { status };
    }, this.token);
  }
}
