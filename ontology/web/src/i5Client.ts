/** Offline I5 only. This module deliberately has no network implementation. */
export type Json = null | boolean | number | string | readonly Json[] | { readonly [key: string]: Json };
type ObjectValue = { readonly [key: string]: Json };
export interface I5Runtime {
  nowMs(): number;
  schedule(delayMs: number, priority: "deadline" | "response", task: () => void): () => void;
}
export type RequestScope = Readonly<{ session_epoch: number; context_epoch: number; request_epoch: number }>;
export type InspectionSelector = Readonly<{ kind: "current" } | { kind: "checkpoint"; store_generation: string; checkpoint: number }>;
export type PageSelector = Readonly<{ kind: "first"; selection: InspectionSelector; limit: number } | { kind: "continue"; cursor: string }>;
export type RecordSelector = Readonly<
  { kind: "timeline"; store_generation: string; checkpoint: number; effective_at: string } |
  { kind: "dataset"; store_generation: string; checkpoint: number; effective_at: string; dataset_uid: string; dataset_manifest_hash: string }
>;
export type ReadIntent =
  | Readonly<{ operation: "capabilities" }>
  | Readonly<{ operation: "catalog-schema"; schema_version: string }>
  | Readonly<{ operation: "catalogs" | "use-cases"; selector: PageSelector }>
  | Readonly<{ operation: "versions"; catalog_id: string; selector: PageSelector }>
  | Readonly<{ operation: "catalog"; catalog_id: string; catalog_version: string; selector: InspectionSelector }>
  | Readonly<{ operation: "catalog-history"; catalog_id: string; catalog_version: string; selector: PageSelector }>
  | Readonly<{ operation: "assignment"; use_case_id: string; selector: InspectionSelector }>
  | Readonly<{ operation: "assignment-history"; use_case_id: string; selector: PageSelector }>
  | Readonly<{ operation: "binding"; use_case_id: string; source_id: string; selector: InspectionSelector }>
  | Readonly<{ operation: "binding-history"; use_case_id: string; source_id: string; selector: PageSelector }>
  | Readonly<{ operation: "record-history"; record_uid: string; selector: PageSelector }>
  | Readonly<{ operation: "record"; record_uid: string; selector: RecordSelector }>;
export type Operation = ReadIntent["operation"];
export type FixtureEnvelope = Readonly<{ status: number; headers: readonly (readonly [string, string])[]; body: Uint8Array }>;
export interface I5FixtureTransport {
  readonly kind: "offline-i5-fixture";
  respond(intent: ReadIntent, scope: RequestScope, signal: AbortSignal): Promise<FixtureEnvelope>;
}

function demand(value: unknown): asserts value {
  if (!value) throw new Error("Invalid offline protocol.");
}
const encoder = new TextEncoder();
const max = Number.MAX_SAFE_INTEGER;
type Decoder<T> = (value: Json) => T;
type Decoded<D> = D extends Decoder<infer T> ? T : never;
function text(minimum = 1, maximum = 128, pattern?: RegExp): Decoder<string> {
  return value => {
    demand(typeof value === "string" && Array.from(value).length >= minimum && Array.from(value).length <= maximum);
    demand(!pattern || pattern.test(value));
    return value;
  };
}
const small = text();
const id = text(1, 128, /^[a-z][a-z0-9]*([._-][a-z0-9]+)*$/);
const uuid = text(36, 36, /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/);
const hash = text(64, 64, /^[0-9a-f]{64}$/);
const version = text(1, 128, /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/);
const prose = text(1, 2000, /\S/u);
const sqlId = text(1, 128, /^[A-Za-z_][A-Za-z0-9_]*$/);
function integer(minimum = 0, maximum = max): Decoder<number> {
  return value => { demand(typeof value === "number" && Number.isSafeInteger(value) && value >= minimum && value <= maximum); return value; };
}
const checkpoint = integer();
const revision = integer(1);
const bool: Decoder<boolean> = value => { demand(typeof value === "boolean"); return value; };
function oneOf<const T extends readonly (string | boolean)[]>(...values: T): Decoder<T[number]> {
  return value => { demand(values.some(item => item === value)); return value as T[number]; };
}
function nullable<T>(decode: Decoder<T>): Decoder<T | null> {
  return value => value === null ? null : decode(value);
}
function array<T>(decode: Decoder<T>, maximum: number, minimum = 0, identity?: (item: T) => string): Decoder<readonly T[]> {
  return value => {
    demand(Array.isArray(value) && value.length >= minimum && value.length <= maximum);
    const result = value.map(item => decode(item));
    if (identity) demand(new Set(result.map(identity)).size === result.length);
    return Object.freeze(result);
  };
}
function object<S extends Record<string, Decoder<unknown>>>(shape: S): Decoder<Readonly<{ [K in keyof S]: Decoded<S[K]> }>> {
  return value => {
    const record = asObject(value);
    demand(Object.keys(record).length === Object.keys(shape).length);
    const result: Record<string, unknown> = Object.create(null) as Record<string, unknown>;
    for (const key of Object.keys(shape)) {
      demand(Object.hasOwn(record, key));
      result[key] = shape[key](record[key]);
    }
    return Object.freeze(result) as Readonly<{ [K in keyof S]: Decoded<S[K]> }>;
  };
}
export function asObject(value: Json): ObjectValue {
  demand(value !== null && typeof value === "object" && !Array.isArray(value));
  return value as ObjectValue;
}
const jsonObject: Decoder<ObjectValue> = asObject;
function refine<T>(decode: Decoder<T>, check: (value: T) => boolean): Decoder<T> {
  return value => { const result = decode(value); demand(check(result)); return result; };
}
export function validDate(value: string): boolean {
  if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value)) return false;
  const [y, m, d] = value.split("-").map(Number);
  const days = [31, y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  return y >= 1 && m >= 1 && m <= 12 && d >= 1 && d <= days[m - 1];
}
const date: Decoder<string> = value => { const result = text(10, 10)(value); demand(validDate(result)); return result; };
export function validInstant(value: string): boolean {
  return /^[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,7})?Z$/.test(value) && validDate(value.slice(0, 10));
}
const utc: Decoder<string> = value => { const result = text(20, 28)(value); demand(validInstant(result)); return result; };
/** Lexical comparison at 100 ns precision, without millisecond rounding. */
export function compareInstants(a: string, b: string): number {
  demand(validInstant(a) && validInstant(b));
  const key = (v: string) => v.slice(0, 19) + "." + (v.slice(19, -1).replace(/^\./, "")).padEnd(7, "0");
  return key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0;
}
const cursor: Decoder<string> = value => { const result = text(1, 4096)(value); demand(encoder.encode(result).length <= 4096); return result; };
const lifecycle = oneOf("draft", "validated", "reviewed", "published", "retired");
const completeness = oneOf("complete", "partial", "baseline-only", "unavailable");
const origin = oneOf("authenticated", "mock-import", "operator-import", "recovery");
const stampDecoder = object({ store_generation: uuid, recorded_checkpoint: checkpoint });
const releaseDecoder = object({ release_uid: uuid, hash_domain: oneOf("ontology-published-canonical-document-v1"), release_hash: hash });
const gapDecoder = refine(object({
  code: oneOf("baseline-only", "overwritten-legacy-body", "missing-source-history", "retention-disposed", "redacted", "unsupported-format", "legacy-events-not-exposed"),
  from_revision: nullable(checkpoint), to_revision: nullable(checkpoint),
}), gap => gap.from_revision === null || gap.to_revision === null || gap.from_revision <= gap.to_revision);
const pinDecoder = object({
  store_generation: uuid, use_case_uid: uuid, use_case_id: id, assignment_revision: revision,
  catalog_uid: uuid, catalog_id: id, catalog_version: version, release_uid: uuid, release_hash: hash,
  hash_domain: oneOf("ontology-published-canonical-document-v1"),
});
const sourceDecoder = object({
  source_uid: uuid, source_id: id, snapshot: object({ column: sqlId, value: date }),
  dataset_version: id, calculation_version: id,
});
const boundDecoder = object({
  binding_uid: uuid, binding_revision: revision, source: sourceDecoder, dataset_uid: uuid,
  dataset_manifest_hash: hash, snapshot_uid: uuid, snapshot_manifest_hash: hash,
  record_contracts: array(object({ contract_uid: uuid, contract_version: small, schema_hash: hash }), 16, 1, item => item.contract_uid),
  calculation_code_hash: hash,
});
const executionDecoder = object({ catalog_pin: pinDecoder, bound_dataset: boundDecoder });
const catalogTargetDecoder = object({ kind: oneOf("catalog-pin"), pin: pinDecoder });
const executionTargetDecoder = object({ kind: oneOf("execution-pin"), pin: executionDecoder });
const recordTargetDecoder = object({ kind: oneOf("record"), record_uid: uuid, record_revision: revision, segment_no: nullable(revision) });
const targetDecoder = (value: Json) => {
  const v = asObject(value);
  if (v.kind === "catalog-pin") return catalogTargetDecoder(value);
  if (v.kind === "execution-pin") return executionTargetDecoder(value);
  return recordTargetDecoder(value);
};
const historyDecoder = refine(object({
  change_ref: uuid, change_seq: checkpoint, recorded_at: utc, action: id, revision,
  content_revision: nullable(revision), actor_ref: nullable(id), origin,
  prior_target: nullable(targetDecoder), new_target: nullable(targetDecoder), inspection_only: oneOf(true),
  availability: oneOf("available", "unavailable"), history_completeness: completeness,
}), event => event.content_revision === null || event.content_revision <= event.revision);
const rangeDecoder = refine(object({ from: utc, to: nullable(utc) }), v => v.to === null || compareInstants(v.from, v.to) < 0);
const summaryDecoder = object({
  record_uid: uuid, record_revision: revision, change_seq: checkpoint, recorded_at: utc,
  effective_ranges: array(rangeDecoder, 2000), content_hash: nullable(hash), origin, history_completeness: completeness,
});
const segmentDecoder = refine(object({
  segment_no: revision, effective_from: utc, effective_to: nullable(utc), operation: oneOf("upsert", "tombstone"),
  snapshot_uid: uuid, ingest_uid: uuid, calculation_uid: nullable(uuid), payload: nullable(jsonObject),
  endpoints: array(object({ direction: oneOf("source", "target"), entity_record_uid: uuid }), 2, 0, v => v.direction),
  input_links: array(object({ record_uid: uuid, record_revision: revision, segment_no: revision, role: id }), 200, 0, v => canonical(v)),
}), s => (s.payload === null) === (s.operation === "tombstone") && (s.effective_to === null || compareInstants(s.effective_from, s.effective_to) < 0));
const datasetDecoder = object({
  dataset_uid: uuid, dataset_manifest_hash: hash, snapshot_uid: uuid, snapshot_manifest_hash: hash,
  source_uid: uuid, snapshot_as_of_date: date, dataset_version: id, calculation_version: id,
  dataset_state_at_checkpoint: oneOf("sealed", "withdrawn"), current_dataset_state: oneOf("sealed", "withdrawn", "unavailable"),
});
const typedKeyDecoder: Decoder<readonly [string, string, string | number | boolean]> = value => {
  demand(Array.isArray(value) && value.length === 3);
  const property = id(value[0]);
  const kind = oneOf("string", "integer", "boolean")(value[1]);
  const scalar = value[2];
  if (kind === "string") demand(typeof scalar === "string");
  if (kind === "integer") demand(typeof scalar === "number" && Number.isSafeInteger(scalar));
  if (kind === "boolean") demand(typeof scalar === "boolean");
  return Object.freeze([property, kind, scalar as string | number | boolean]);
};
const recordDecoder = refine(object({
  record_uid: uuid, record_kind: oneOf("entity", "relationship", "evidence"), record_revision: revision, source_uid: uuid,
  definition_uid: nullable(uuid), evidence_kind: nullable(id),
  key: array(typedKeyDecoder, 32, 1, key => key[0]), release: releaseDecoder, contract_hash: hash, stamp: stampDecoder,
  segment: nullable(segmentDecoder), historical_availability: oneOf("available", "tombstoned", "redacted", "unavailable"),
  release_state_at_checkpoint: lifecycle, current_release_state: oneOf("draft", "validated", "reviewed", "published", "retired", "unavailable"),
  selected_dataset: nullable(datasetDecoder), inspection_only: oneOf(true), history_completeness: completeness, gaps: array(gapDecoder, 20), correlation_id: uuid,
}), v => (v.definition_uid === null) !== (v.evidence_kind === null) &&
  (v.record_kind === "evidence") === (v.evidence_kind !== null) && v.segment !== null &&
  (v.historical_availability === "available" && v.segment.operation === "upsert" || v.historical_availability === "tombstoned" && v.segment.operation === "tombstone") &&
  (v.history_completeness === "complete") === (v.gaps.length === 0));
const catalogDecoder = refine(object({
  catalog: jsonObject, catalog_uid: uuid, version_uid: uuid, revision, content_revision: nullable(revision),
  state: lifecycle, current_state: lifecycle, document_hash: hash, release: nullable(releaseDecoder), stamp: stampDecoder,
  inspection_only: bool, history_completeness: completeness, gaps: array(gapDecoder, 20),
}), v => (v.history_completeness === "complete") === (v.gaps.length === 0) &&
  (v.content_revision === null ? v.gaps.length > 0 : v.content_revision <= v.revision) &&
  (!["published", "retired"].includes(v.state) || v.release !== null) &&
  (!(v.state === "retired" || v.current_state === "retired") || v.inspection_only));
const assignmentDecoder = refine(object({
  use_case_uid: uuid, use_case_id: id, assignment_revision: checkpoint, target: nullable(pinDecoder),
  state: oneOf("unassigned", "draft", "validated", "reviewed", "published", "retired"),
  current_state: oneOf("unassigned", "draft", "validated", "reviewed", "published", "retired"),
  stamp: stampDecoder, inspection_only: bool, correlation_id: uuid, history_completeness: completeness,
}), v => (v.target === null) === (v.state === "unassigned") &&
  (!v.target || v.target.assignment_revision === v.assignment_revision && v.target.use_case_uid === v.use_case_uid && v.target.use_case_id === v.use_case_id) &&
  (!(v.state === "retired" || v.current_state === "retired") || v.inspection_only));
const bindingDecoder = refine(object({
  use_case_uid: uuid, source_uid: uuid, source_id: id, binding_uid: nullable(uuid), binding_revision: checkpoint,
  state: oneOf("bound", "unbound", "unavailable"), current_state: oneOf("bound", "unbound", "unavailable"),
  target: nullable(executionDecoder), stamp: stampDecoder, inspection_only: oneOf(true), correlation_id: uuid, history_completeness: completeness,
}), v => (v.binding_revision === 0 ? v.binding_uid === null && v.state === "unbound" && v.target === null : v.binding_uid !== null) &&
  !(v.state === "unbound" && v.target || v.state === "bound" && !v.target) &&
  (!v.target || v.target.bound_dataset.binding_uid === v.binding_uid && v.target.bound_dataset.binding_revision === v.binding_revision &&
    v.target.bound_dataset.source.source_uid === v.source_uid && v.target.bound_dataset.source.source_id === v.source_id && v.target.catalog_pin.use_case_uid === v.use_case_uid));
const capabilitiesDecoder = object({
  contract: oneOf("ontology-v1-proposed"), mode: oneOf("authenticated-synthetic-proposal"), stamp: stampDecoder,
  correlation_id: uuid, catalog_schema_versions: array(small, 8, 1, v => v), registered_tools: array(small, 0),
});
const schemaDecoder = object({ schema_version: small, schema_hash: hash, format_uid: uuid, schema: jsonObject, stamp: stampDecoder, correlation_id: uuid });
const actions = array(oneOf("read", "history"), 2, 1, v => v);
const catalogCapabilityDecoder = object({ catalog_id: id, name: prose, actions });
const useCaseCapabilityDecoder = object({ use_case_id: id, name: prose, actions });
const versionDecoder = refine(object({
  catalog_id: id, catalog_version: version, revision, content_revision: nullable(revision), state: lifecycle, current_state: lifecycle, release: nullable(releaseDecoder),
}), v => v.content_revision === null || v.content_revision <= v.revision);
function page<T>(decode: Decoder<T>) {
  return refine(object({
    items: array(decode, 100), next_cursor: nullable(cursor), stamp: stampDecoder, inspection_only: bool,
    correlation_id: uuid, history_completeness: completeness, gaps: array(gapDecoder, 20),
  }), v => (v.history_completeness === "complete") === (v.gaps.length === 0) && (v.items.length > 0 || v.next_cursor === null));
}
const decoders = {
  capabilities: capabilitiesDecoder, "catalog-schema": schemaDecoder, catalogs: page(catalogCapabilityDecoder),
  "use-cases": page(useCaseCapabilityDecoder), versions: page(versionDecoder), catalog: catalogDecoder,
  "catalog-history": page(historyDecoder), assignment: assignmentDecoder, "assignment-history": page(historyDecoder),
  binding: bindingDecoder, "binding-history": page(historyDecoder), "record-history": page(summaryDecoder), record: recordDecoder,
} as const;
export type Results = { readonly [K in Operation]: Decoded<(typeof decoders)[K]> };
export type ResultOf<K extends Operation> = Results[K];
export type Stamp = Decoded<typeof stampDecoder>;
export type CatalogPin = Decoded<typeof pinDecoder>;
export type ExecutionPin = Decoded<typeof executionDecoder>;
export type TargetRef = Decoded<typeof targetDecoder>;
export type HistoryEvent = Decoded<typeof historyDecoder>;
export type RecordView = Results["record"];
export type CatalogView = Results["catalog"];
export type AssignmentView = Results["assignment"];
export type BindingView = Results["binding"];
export type RecordRevisionSummary = Decoded<typeof summaryDecoder>;
export type AnyResult = Results[Operation];

/** I3 fixed read errors, not the broader proposed mutation catalog. */
export const I5_ERRORS = {
  "request-invalid": [400, "Invalid request."],
  "authentication-required": [401, "Authentication required."], "reauthentication-required": [401, "Reauthentication required."],
  "scope-denied": [403, "Operation denied."], "delegation-denied": [403, "Delegation denied."], "origin-denied": [403, "Origin denied."],
  "resource-unavailable": [404, "Resource unavailable."], "operation-unavailable": [404, "Operation unavailable."],
  "store-generation-conflict": [409, "Store generation changed."], "pin-conflict": [409, "Pin changed."],
  "binding-conflict": [409, "Binding changed."], "cursor-stale": [409, "Cursor is stale."],
  "history-unavailable": [410, "History unavailable."], "history-redacted": [410, "History unavailable."],
  "history-disposed": [410, "History unavailable."], "effective-state-unavailable": [410, "Effective state unavailable."],
  "format-unavailable": [410, "Format unavailable."], "request-too-large": [413, "Request too large."],
  "media-type-unsupported": [415, "Unsupported media type."], "validation-failed": [422, "Validation failed."],
  "selector-invalid": [422, "Invalid selector."], "storage-format-unsupported": [422, "Storage format unsupported."],
  "contract-unsupported": [422, "Contract unsupported."], "request-budget-exceeded": [429, "Request budget exceeded."],
  "internal-error": [500, "Internal error."], "evidence-invalid": [502, "Invalid evidence."], "integrity-mismatch": [502, "Integrity mismatch."],
  "storage-unavailable": [503, "Read service unavailable."], "delegation-unavailable": [503, "Delegation unavailable."],
  "audit-unavailable": [503, "Audit unavailable."], "authority-fenced": [503, "Authority unavailable."],
  "capacity-unavailable": [503, "Capacity unavailable."], "deadline-exceeded": [504, "Deadline exceeded."],
} as const;
export type ErrorCode = keyof typeof I5_ERRORS;
const unavailableRecord = object({ kind: oneOf("record"), record_uid: uuid, record_revision: nullable(revision), segment_no: nullable(revision), availability: oneOf("redacted", "unavailable", "disposed") });
const unavailableCatalog = object({ kind: oneOf("catalog-version"), catalog_id: id, catalog_version: version, revision: nullable(revision), availability: oneOf("redacted", "unavailable", "disposed") });
const detailDecoder = object({
  kind: oneOf("history-availability"), history_completeness: completeness, gaps: array(gapDecoder, 5),
  stub: nullable(value => asObject(value).kind === "record" ? unavailableRecord(value) : unavailableCatalog(value)),
});
const issueDecoder = refine(object({
  path: array(value => typeof value === "number" ? checkpoint(value) : oneOf("$unknown", "catalog_version")(value), 16),
  code: oneOf("required", "type", "range", "format", "unknown-field", "reference", "invariant", "unsupported"),
}), v => JSON.stringify(v.path).length <= 256);
const errorDecoder = refine(object({
  code: small, message: text(0, 256), request_id: uuid, correlation_id: uuid, retryable: oneOf(false),
  outcome: oneOf("not-applicable"), issues: array(issueDecoder, 20), issues_truncated: bool, detail: nullable(detailDecoder),
}), v => Object.hasOwn(I5_ERRORS, v.code) && I5_ERRORS[v.code as ErrorCode][1] === v.message &&
  (v.detail === null || I5_ERRORS[v.code as ErrorCode][0] === 410));
export type I3Error = Decoded<typeof errorDecoder>;
export type LocalCode = "protocol-invalid" | "fixture-unavailable" | "cancelled" | "context-superseded" | "local-deadline";
export type ReadOutcome<K extends Operation = Operation> =
  | Readonly<{ kind: "success"; transport: "offline-i5-fixture"; scope: RequestScope; correlation_id: string; value: ResultOf<K> }>
  | Readonly<{ kind: "service-error"; transport: "offline-i5-fixture"; scope: RequestScope; status: number; error: I3Error }>
  | Readonly<{ kind: "local-error"; scope: RequestScope; code: LocalCode }>;
declare const contextBrand: unique symbol;
export type ContextHandle = Readonly<{ [contextBrand]: true }>;
export type ReadTicket<K extends Operation = Operation> = Readonly<{ scope: RequestScope; context: ContextHandle; result: Promise<ReadOutcome<K>> }>;
export type ContextNotice = Readonly<{ context: ContextHandle | null; reason: "context-replaced" | "session-reset" | "disposed" }>;
export interface I5ReadClient {
  currentContext(): ContextHandle;
  replaceContext(key: string): ContextHandle;
  resetSession(): ContextHandle;
  isCurrent(context: ContextHandle): boolean;
  read<I extends ReadIntent>(intent: I, context: ContextHandle, options?: { signal?: AbortSignal }): ReadTicket<I["operation"]>;
  cancel(ticket: ReadTicket): void;
  subscribe(listener: (notice: ContextNotice) => void): () => void;
  dispose(): void;
}

/** Raw bounded parser. Duplicate (including escaped) keys never reach JSON.parse. */
export function decodeI5Json(bytes: Uint8Array, byteLimit = 1024 * 1024): Json {
  demand(bytes instanceof Uint8Array && bytes.byteLength <= byteLimit);
  demand(!(bytes[0] === 239 && bytes[1] === 187 && bytes[2] === 191));
  const input = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  let at = 0, tokens = 0;
  const count = () => demand(++tokens <= 65536);
  const white = () => { while (/[ \r\n\t]/.test(input[at] ?? "") && at < input.length) at++; };
  const string = (): string => {
    const start = at++;
    while (at < input.length) {
      const code = input.charCodeAt(at++);
      if (code === 34) {
        const parsed: unknown = JSON.parse(input.slice(start, at));
        demand(typeof parsed === "string");
        return parsed;
      }
      demand(code >= 32);
      if (code === 92) {
        const escape = input[at++];
        demand('"\\/bfnrtu'.includes(escape ?? "!"));
        if (escape === "u") { demand(/^[0-9a-fA-F]{4}$/.test(input.slice(at, at + 4))); at += 4; }
      }
    }
    throw new Error("Invalid offline protocol.");
  };
  const value = (depth: number): Json => {
    white(); count();
    const ch = input[at];
    if (ch === '"') return string();
    if (ch === "{" || ch === "[") {
      demand(depth <= 32);
      at++; white();
      const close = ch === "{" ? "}" : "]";
      const entries: Json[] = [];
      const record: Record<string, Json> = Object.create(null) as Record<string, Json>;
      if (input[at] === close) { at++; return ch === "{" ? Object.freeze(record) : Object.freeze(entries); }
      while (true) {
        white();
        if (ch === "{") {
          demand(input[at] === '"'); count();
          const key = string();
          demand(!Object.hasOwn(record, key)); white(); demand(input[at++] === ":");
          record[key] = value(depth + 1);
        } else entries.push(value(depth + 1));
        white();
        if (input[at] === close) { at++; break; }
        demand(input[at++] === ",");
      }
      return ch === "{" ? Object.freeze(record) : Object.freeze(entries);
    }
    for (const [word, literal] of [["null", null], ["true", true], ["false", false]] as const) {
      if (input.startsWith(word, at)) { at += word.length; return literal; }
    }
    const match = /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(input.slice(at));
    demand(match && match[0].length <= 128);
    const raw = match[0]; at += raw.length;
    const number = Number(raw);
    demand(Number.isFinite(number));
    const [mantissa, exponent = "0"] = raw.toLowerCase().split("e");
    const digits = mantissa.replace(/[-.]/g, "");
    const nonzero = /[1-9]/.test(digits);
    demand(!(number === 0 && nonzero));
    const scale = Number(exponent) - (mantissa.split(".")[1]?.length ?? 0);
    // Test exact mathematical integrality before conversion, not rounded Number.isInteger alone.
    const trailing = /0*$/.exec(digits)?.[0].length ?? 0;
    const exactlyIntegral = !nonzero || scale >= 0 || trailing >= -scale;
    if (nonzero && exactlyIntegral) {
      const significant = digits.replace(/^0+/, "");
      const integralLength = significant.length + scale;
      demand(integralLength <= 16);
      const magnitude = scale >= 0 ? significant + "0".repeat(scale) : significant.slice(0, significant.length + scale);
      demand(BigInt(magnitude || "0") <= BigInt(max));
    }
    // Fractional decimal tokens must not acquire integer semantics through
    // binary64 rounding (for example 0.99999999999999999 -> 1).
    demand(!Number.isInteger(number) || exactlyIntegral);
    // Rounded-to-integral out-of-range values are also unsafe.
    demand(!Number.isInteger(number) || Math.abs(number) <= max);
    return number;
  };
  const result = value(1); white(); demand(at === input.length); return result;
}

export function canonical(value: unknown): string {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    return "{" + Object.keys(record).sort().map(key => JSON.stringify(key) + ":" + canonical(record[key])).join(",") + "}";
  }
  const result = JSON.stringify(value);
  demand(result !== undefined);
  return result;
}
export function resourceKey(intent: ReadIntent): string {
  switch (intent.operation) {
    case "capabilities": return "/ontology/v1/capabilities";
    case "catalog-schema": return "/ontology/v1/catalog-schema";
    case "catalogs": return "/ontology/v1/catalogs";
    case "use-cases": return "/ontology/v1/use-cases";
    case "versions": return `/ontology/v1/catalogs/${intent.catalog_id}/versions`;
    case "catalog": case "catalog-history": return `/ontology/v1/catalogs/${intent.catalog_id}/versions/${intent.catalog_version}${intent.operation === "catalog-history" ? "/history" : ""}`;
    case "assignment": case "assignment-history": return `/ontology/v1/use-cases/${intent.use_case_id}/${intent.operation === "assignment" ? "assignment" : "history"}`;
    case "binding": case "binding-history": return `/ontology/v1/use-cases/${intent.use_case_id}/sources/${intent.source_id}/binding${intent.operation === "binding-history" ? "/history" : ""}`;
    case "record": case "record-history": return `/ontology/v1/records/${intent.record_uid}${intent.operation === "record-history" ? "/history" : ""}`;
  }
}
export const firstPage = (selection: InspectionSelector = { kind: "current" }): PageSelector => ({ kind: "first", selection, limit: 50 });
export const pageOperations = new Set<Operation>(["catalogs", "use-cases", "versions", "catalog-history", "assignment-history", "binding-history", "record-history"]);
function validateIntent(intent: ReadIntent): void {
  const value = asObject(intent as unknown as Json);
  demand(typeof value.operation === "string" && Object.hasOwn(decoders, value.operation));
  const fields = ["operation"];
  if ("catalog_id" in intent) { id(intent.catalog_id); fields.push("catalog_id"); }
  if ("catalog_version" in intent) { version(intent.catalog_version); fields.push("catalog_version"); }
  if ("use_case_id" in intent) { id(intent.use_case_id); fields.push("use_case_id"); }
  if ("source_id" in intent) { id(intent.source_id); fields.push("source_id"); }
  if ("record_uid" in intent) { uuid(intent.record_uid); fields.push("record_uid"); }
  if (intent.operation === "catalog-schema") { small(intent.schema_version); fields.push("schema_version"); }
  // Required identities are checked independently of the caller's TypeScript shape.
  const required: Partial<Record<Operation, readonly string[]>> = {
    versions: ["catalog_id"], catalog: ["catalog_id", "catalog_version"], "catalog-history": ["catalog_id", "catalog_version"],
    assignment: ["use_case_id"], "assignment-history": ["use_case_id"], binding: ["use_case_id", "source_id"], "binding-history": ["use_case_id", "source_id"],
    record: ["record_uid"], "record-history": ["record_uid"], "catalog-schema": ["schema_version"],
  };
  const expected = ["operation", ...(required[intent.operation] ?? []), ...(intent.operation !== "capabilities" && intent.operation !== "catalog-schema" ? ["selector"] : [])].sort();
  demand(canonical(Object.keys(value).sort()) === canonical(expected));
  if ("selector" in intent) {
    fields.push("selector");
    const sel = intent.selector;
    const current = object({ kind: oneOf("current") });
    const historical = object({ kind: oneOf("checkpoint"), store_generation: uuid, checkpoint });
    const aggregate = (v: Json) => asObject(v).kind === "current" ? current(v) : historical(v);
    if (pageOperations.has(intent.operation)) {
      const raw = sel as unknown as Json;
      if (asObject(raw).kind === "continue") object({ kind: oneOf("continue"), cursor })(raw);
      else object({ kind: oneOf("first"), selection: aggregate, limit: integer(1, 100) })(raw);
    } else if (intent.operation === "record") {
      const base = { store_generation: uuid, checkpoint, effective_at: utc };
      if (intent.selector.kind === "dataset") object({ kind: oneOf("dataset"), ...base, dataset_uid: uuid, dataset_manifest_hash: hash })(sel as unknown as Json);
      else object({ kind: oneOf("timeline"), ...base })(sel as unknown as Json);
    } else aggregate(sel as unknown as Json);
  }
  demand(fields.length === Object.keys(value).length);
}
type Chain = { context: ContextHandle; limit: number; stamp: Stamp; inspection: boolean; coverage: string; last: readonly (number | string)[]; seen: Set<string>; cursors: Set<string>; cursor: string | null };
function compareKeys(a: readonly (string | number)[], b: readonly (string | number)[]): number {
  for (let i = 0; i < a.length; i++) {
    if (a[i] === b[i]) continue;
    return a[i] < b[i] ? -1 : 1;
  }
  return 0;
}
function pageKey(operation: Operation, item: ObjectValue): readonly (string | number)[] {
  switch (operation) {
    case "catalogs": return [id(item.catalog_id)];
    case "use-cases": return [id(item.use_case_id)];
    case "versions": return [version(item.catalog_version)];
    case "record-history": return [checkpoint(item.change_seq), revision(item.record_revision)];
    default: return [checkpoint(item.change_seq), uuid(item.change_ref)];
  }
}

/** Only the consumed catalog fields are interpreted; the offered schema defines their rules. */
export function catalogSources(view: CatalogView): readonly ObjectValue[] {
  const sources = view.catalog.sources;
  demand(Array.isArray(sources));
  return sources.map(asObject);
}
function validateCatalogFields(document: ObjectValue, schema: ObjectValue): void {
  const defs = asObject(schema.$defs);
  const properties = asObject(schema.properties);
  const check = (v: Json, ruleValue: Json, depth = 0): void => {
    demand(depth < 32);
    const rule = asObject(ruleValue);
    if (typeof rule.$ref === "string") {
      demand(rule.$ref.startsWith("#/$defs/"));
      check(v, defs[rule.$ref.slice(8)], depth + 1); return;
    }
    if ("const" in rule) demand(canonical(v) === canonical(rule.const));
    if (Array.isArray(rule.enum)) demand(rule.enum.includes(v));
    if (rule.type === "string") {
      demand(typeof v === "string");
      if (typeof rule.maxLength === "number") demand(Array.from(v).length <= rule.maxLength);
      if (typeof rule.minLength === "number") demand(Array.from(v).length >= rule.minLength);
      if (typeof rule.pattern === "string") demand(new RegExp(rule.pattern, "u").test(v));
      if (rule.format === "date") date(v);
    }
    if (rule.type === "boolean") bool(v);
    if (rule.type === "array") {
      demand(Array.isArray(v));
      if (typeof rule.minItems === "number") demand(v.length >= rule.minItems);
      if (rule.uniqueItems === true) demand(new Set(v.map(canonical)).size === v.length);
      for (const entry of v) check(entry, rule.items, depth + 1);
    }
    if (rule.type === "object") {
      const rec = asObject(v);
      const props = rule.properties ? asObject(rule.properties) : {};
      if (Array.isArray(rule.required)) for (const key of rule.required) { demand(typeof key === "string" && Object.hasOwn(rec, key)); }
      for (const key of Object.keys(rec)) {
        if (rule.propertyNames) check(key, rule.propertyNames, depth + 1);
        if (Object.hasOwn(props, key)) check(rec[key], props[key], depth + 1);
        else if (rule.additionalProperties === false) demand(false);
        else if (rule.additionalProperties && typeof rule.additionalProperties === "object") check(rec[key], rule.additionalProperties, depth + 1);
      }
    }
  };
  // Validate consumed root/source metadata against the actual admitted format.
  for (const key of ["schema_version", "catalog_id", "catalog_version", "name", "description", "is_synthetic", "sources"]) {
    demand(Object.hasOwn(document, key) && Object.hasOwn(properties, key)); check(document[key], properties[key]);
  }
  demand(document.schema_version === "1.0.0");
  version(document.catalog_version);
  const sources = document.sources;
  demand(Array.isArray(sources));
  demand(new Set(sources.map(v => id(asObject(v).id))).size === sources.length);
}

export function createI5Client({ transport, runtime }: { transport: I5FixtureTransport; runtime: I5Runtime }): I5ReadClient {
  demand(transport.kind === "offline-i5-fixture");
  let session = 1, contextEpoch = 1, request = 0, disposed = false;
  const handles = new WeakSet<object>(), tickets = new WeakSet<object>();
  const newHandle = (): ContextHandle => {
    const handle = Object.freeze({}) as ContextHandle; handles.add(handle); return handle;
  };
  let context = newHandle();
  let schema: ObjectValue | null = null, generation: string | null = null;
  const listeners = new Set<(notice: ContextNotice) => void>();
  const chains = new Map<string, Chain>();
  let pending: { ticket: ReadTicket; end: (code: LocalCode) => void } | null = null;
  function fault(): never { throw new Error("Offline inspection control unavailable."); }
  function alive() { if (disposed) fault(); }
  function increment(n: number) {
    if (n >= max) { client.dispose(); fault(); }
    return n + 1;
  }
  function notice(reason: ContextNotice["reason"]) {
    for (const listener of [...listeners]) { try { listener({ context: disposed ? null : context, reason }); } catch { /* never expose observer diagnostics */ } }
  }
  function invalidate(reason: "context-replaced" | "session-reset") {
    alive(); contextEpoch = increment(contextEpoch); context = newHandle();
    pending?.end("context-superseded"); chains.clear(); notice(reason); return context;
  }
  function validateResult(intent: ReadIntent, raw: Json, correlation: string): AnyResult {
    const decoded = decoders[intent.operation](raw);
    const root = asObject(decoded as unknown as Json);
    const stamp = stampDecoder(root.stamp);
    if (root.correlation_id !== undefined) demand(root.correlation_id === correlation);
    demand(generation === null || generation === stamp.store_generation);
    let selection: InspectionSelector | RecordSelector | null = null;
    if ("selector" in intent) {
      const s = intent.selector;
      selection = s.kind === "first" ? s.selection : s.kind === "continue" ? null : s;
    }
    if (selection && selection.kind !== "current") demand(stamp.store_generation === selection.store_generation && stamp.recorded_checkpoint === selection.checkpoint);
    if ((selection && selection.kind !== "current" || intent.operation.endsWith("history") || intent.operation === "record") && "inspection_only" in root) demand(root.inspection_only === true);
    const inspectPin = (pin: CatalogPin) => demand(pin.store_generation === stamp.store_generation);
    if (intent.operation === "catalog-schema") {
      const view = decoded as Results["catalog-schema"];
      demand(view.schema_version === intent.schema_version && view.schema_version === "1.0.0");
      demand(asObject(asObject(view.schema.properties).schema_version).const === "1.0.0");
      schema = view.schema;
    }
    if (intent.operation === "catalog") {
      const view = decoded as CatalogView;
      demand(schema && view.catalog.catalog_id === intent.catalog_id && view.catalog.catalog_version === intent.catalog_version);
      validateCatalogFields(view.catalog, schema);
    }
    if (intent.operation === "assignment") {
      const view = decoded as AssignmentView;
      demand(view.use_case_id === intent.use_case_id); if (view.target) inspectPin(view.target);
    }
    if (intent.operation === "binding") {
      const view = decoded as BindingView;
      demand(view.source_id === intent.source_id);
      if (view.target) { inspectPin(view.target.catalog_pin); demand(view.target.catalog_pin.use_case_id === intent.use_case_id); }
    }
    if (intent.operation === "record") {
      const view = decoded as RecordView, s = intent.selector;
      demand(view.record_uid === intent.record_uid && view.segment);
      demand(compareInstants(s.effective_at, view.segment.effective_from) >= 0 && (view.segment.effective_to === null || compareInstants(s.effective_at, view.segment.effective_to) < 0));
      if (s.kind === "timeline") demand(view.selected_dataset === null);
      else demand(view.selected_dataset && view.selected_dataset.dataset_uid === s.dataset_uid && view.selected_dataset.dataset_manifest_hash === s.dataset_manifest_hash && view.selected_dataset.source_uid === view.source_uid && view.selected_dataset.snapshot_uid === view.segment.snapshot_uid);
    }
    if (pageOperations.has(intent.operation)) {
      demand("selector" in intent);
      const items = root.items; demand(Array.isArray(items));
      const key = resourceKey(intent), selector = intent.selector as PageSelector;
      const previous = selector.kind === "continue" ? chains.get(key) : undefined;
      if (selector.kind === "continue") {
        demand(previous && previous.context === context && previous.cursor === selector.cursor);
        demand(canonical(previous.stamp) === canonical(stamp) && previous.inspection === root.inspection_only && previous.coverage === canonical([root.history_completeness, root.gaps]));
        demand(items.length > 0);
      }
      const limit = selector.kind === "first" ? selector.limit : previous?.limit;
      demand(limit !== undefined && items.length <= limit);
      const seen = new Set(previous?.seen), cursors = new Set(previous?.cursors);
      let last = previous?.last;
      for (const rawItem of items) {
        const item = asObject(rawItem), order = pageKey(intent.operation, item);
        const identity = intent.operation === "record-history" ? canonical([item.record_uid, item.record_revision]) :
          String(item.catalog_id ?? item.use_case_id ?? item.change_ref ?? item.catalog_version);
        // Versions share a catalog identity; their unique identity is the exact version.
        const unique = intent.operation === "versions" ? String(item.catalog_version) : identity;
        demand(!seen.has(unique) && (!last || compareKeys(last, order) < 0)); seen.add(unique); last = order;
        if (typeof item.change_seq === "number") demand(item.change_seq <= stamp.recorded_checkpoint);
        if ("catalog_id" in intent && intent.operation === "versions") demand(item.catalog_id === intent.catalog_id);
        if ("record_uid" in intent) demand(item.record_uid === intent.record_uid);
        for (const field of ["prior_target", "new_target"]) {
          if (item[field]) {
            const target = targetDecoder(item[field]);
            if (target.kind === "catalog-pin") inspectPin(target.pin);
            if (target.kind === "execution-pin") inspectPin(target.pin.catalog_pin);
            if ("use_case_id" in intent && target.kind !== "record") {
              const pin = target.kind === "catalog-pin" ? target.pin : target.pin.catalog_pin;
              demand(pin.use_case_id === intent.use_case_id);
            }
            if ("source_id" in intent && target.kind === "execution-pin") demand(target.pin.bound_dataset.source.source_id === intent.source_id);
          }
        }
      }
      const next = root.next_cursor === null ? null : cursor(root.next_cursor);
      if (next !== null) { demand(!cursors.has(next)); cursors.add(next); }
      chains.set(key, { context, limit, stamp, inspection: bool(root.inspection_only), coverage: canonical([root.history_completeness, root.gaps]), last: last ?? [], seen, cursors, cursor: next });
    }
    generation = stamp.store_generation;
    return decoded;
  }
  const client: I5ReadClient = {
    currentContext() { alive(); return context; },
    isCurrent(handle) { return !disposed && handle === context && handles.has(handle); },
    replaceContext(key) {
      try { demand(typeof key === "string" && encoder.encode(key).length <= 16384); demand(canonical(decodeI5Json(encoder.encode(key), 16384)) === key); } catch { fault(); }
      return invalidate("context-replaced");
    },
    resetSession() { alive(); session = increment(session); schema = null; generation = null; return invalidate("session-reset"); },
    subscribe(listener) { alive(); listeners.add(listener); return () => { listeners.delete(listener); }; },
    cancel(ticket) { if (!tickets.has(ticket)) fault(); if (pending?.ticket === ticket) pending.end("cancelled"); },
    dispose() {
      if (disposed) return;
      disposed = true; pending?.end("context-superseded"); chains.clear(); schema = null; generation = null; notice("disposed"); listeners.clear();
    },
    read<I extends ReadIntent>(intent: I, handle: ContextHandle, options?: { signal?: AbortSignal }): ReadTicket<I["operation"]> {
      type K = I["operation"];
      alive(); if (!handles.has(handle)) fault();
      pending?.end("context-superseded"); request = increment(request);
      const scope = Object.freeze({ session_epoch: session, context_epoch: contextEpoch, request_epoch: request });
      let resolve!: (outcome: ReadOutcome<K>) => void;
      const result = new Promise<ReadOutcome<K>>(done => { resolve = done; });
      const ticket = Object.freeze({ scope, context: handle, result }); tickets.add(ticket);
      const controller = new AbortController();
      let captured: ReadIntent;
      let chainResource: string | null = null, ownedChain: Chain | undefined;
      const invalidateChain = () => {
        if (chainResource !== null && chains.get(chainResource) === ownedChain) chains.delete(chainResource);
      };
      let deadline = 0;
      let terminal = false, cancelTimer = () => {}, cancelStart = () => {};
      const external = () => end("cancelled");
      const cleanup = () => {
        // A failing injected cleanup must not prevent ticket settlement.
        for (const cancel of [cancelStart, cancelTimer]) { try { cancel(); } catch { /* fixed local outcomes only */ } }
        cancelStart = () => {}; cancelTimer = () => {};
        try { options?.signal?.removeEventListener("abort", external); } catch { /* no raw collaborator diagnostics */ }
        if (pending?.ticket === ticket) pending = null;
      };
      const finish = (outcome: ReadOutcome<K>) => {
        if (terminal) return;
        terminal = true; cleanup();
        resolve(outcome);
      };
      const end = (code: LocalCode) => {
        if (terminal) return;
        // Mark terminal BEFORE an abort-ignoring collaborator can release.
        terminal = true; cleanup(); invalidateChain();
        try { controller.abort(); } catch { /* settlement never depends on abort observers */ }
        resolve({ kind: "local-error", scope, code });
      };
      pending = { ticket, end };
      const current = () => {
        if (terminal) return false;
        if (!client.isCurrent(handle)) { end("context-superseded"); return false; }
        try {
          const now = runtime.nowMs();
          demand(Number.isSafeInteger(now) && now >= 0);
          if (now >= deadline) { end("local-deadline"); return false; }
        } catch { end("fixture-unavailable"); return false; }
        return true;
      };
      if (handle !== context) { end("context-superseded"); return ticket; }
      try {
        validateIntent(intent);
        captured = decodeI5Json(encoder.encode(canonical(intent))) as unknown as ReadIntent;
        if (pageOperations.has(captured.operation) && "selector" in captured) {
          chainResource = resourceKey(captured);
          ownedChain = chains.get(chainResource);
          const selector = captured.selector as PageSelector;
          if (selector.kind === "continue") {
            // A cursor must belong to this client's active resource/context
            // before a transport collaborator is allowed to see the intent.
            demand(ownedChain && ownedChain.context === handle && ownedChain.cursor === selector.cursor);
          } else {
            chains.delete(chainResource); ownedChain = undefined;
          }
        }
      } catch { end("protocol-invalid"); return ticket; }
      if (options?.signal?.aborted) { end("cancelled"); return ticket; }
      try {
        const allocated = runtime.nowMs();
        demand(Number.isSafeInteger(allocated) && allocated >= 0 && allocated <= max - 60000);
        deadline = allocated + 60000;
        options?.signal?.addEventListener("abort", external, { once: true });
        cancelTimer = runtime.schedule(60000, "deadline", () => end("local-deadline"));
        // Retain both cancellations: even a never-started ticket must release
        // its zero-delay task when cancelled, superseded or disposed.
        cancelStart = runtime.schedule(0, "response", () => {
        cancelStart = () => {};
        if (!current()) return;
        let response: Promise<FixtureEnvelope>;
        try { response = transport.respond(captured, scope, controller.signal); }
        catch { end("fixture-unavailable"); return; }
        void response.then(envelope => {
          if (!current()) return;
          try {
            demand(Number.isSafeInteger(envelope.status) && envelope.headers.length <= 16);
            const headers = new Map<string, string>(); let bytes = 0;
            for (const pair of envelope.headers) {
              demand(pair.length === 2);
              const [name, value] = pair;
              demand(typeof name === "string" && typeof value === "string" && !/[\r\n\0]/.test(name + value));
              const lower = name.toLowerCase(); demand(!headers.has(lower));
              demand(["content-type", "cache-control", "x-ontology-contract", "x-correlation-id"].includes(lower) ||
                lower === "www-authenticate" && envelope.status === 401 && value === "Bearer" ||
                lower === "allow" && envelope.status === 405 && value === "GET");
              bytes += encoder.encode(name + value).length; headers.set(lower, value);
            }
            demand(bytes <= 8192 && /^application\/json(?:; charset=utf-8)?$/.test(headers.get("content-type") ?? ""));
            demand(headers.get("cache-control") === "no-store" && headers.get("x-ontology-contract") === "ontology-v1-proposed");
            const correlation = uuid(headers.get("x-correlation-id") ?? null);
            const raw = decodeI5Json(envelope.body, envelope.status === 200 ? 1048576 : 8192);
            if (!current()) return;
            if (envelope.status === 200) {
              const value = validateResult(captured, raw, correlation) as ResultOf<K>;
              if (chainResource !== null) ownedChain = chains.get(chainResource);
              if (current()) finish({ kind: "success", transport: "offline-i5-fixture", scope, correlation_id: correlation, value });
            } else {
              const error = errorDecoder(raw), expected = I5_ERRORS[error.code as ErrorCode][0];
              demand(envelope.status === expected || envelope.status === 405 && error.code === "operation-unavailable");
              demand(error.correlation_id === correlation);
              const stub = error.detail?.stub;
              if (stub?.kind === "record") demand("record_uid" in captured && captured.record_uid === stub.record_uid);
              if (stub?.kind === "catalog-version") demand("catalog_id" in captured && captured.catalog_id === stub.catalog_id && "catalog_version" in captured && captured.catalog_version === stub.catalog_version);
              invalidateChain();
              if (current()) finish({ kind: "service-error", transport: "offline-i5-fixture", scope, status: envelope.status, error });
            }
          } catch { if (current()) end("protocol-invalid"); }
        }, () => { if (current()) end("fixture-unavailable"); });
        });
      } catch { end("fixture-unavailable"); }
      return ticket;
    },
  };
  return client;
}
