import schemaText from "../../../contracts/catalog.schema.json?raw";
import type { Catalog, CatalogSchema, State } from "../api";

export type CatalogDocument = Catalog & { is_synthetic: true };
export type Role = "editor" | "reviewer" | "publisher";
export type WebConfig = { tenant_id: string; client_id: string; api_scope: string; authority: string; redirect_uri: string };
export type Capabilities = { catalogs: { catalog_id: string; roles: Role[] }[]; use_case_ids: string[]; features: string[] };
export type Pin = { catalog_id: string; catalog_version: string; release_id: string; published_revision: number; release_sha256: string };
export type Summary = { catalog_id: string; catalog_version: string; revision: number; state: State; document_sha256: string; release: Pin | null };
export type VersionRecord = Summary & {
  catalog: CatalogDocument;
  validation: { document_sha256: string; schema_sha256: string } | null;
  review: { reviewer_ref: string; reviewed_at: string; document_sha256: string } | null;
};
export type Assignment = { use_case_id: string; revision: number; target: Pin | null; target_state: "published" | "retired" | null };
export type HistoryEvent = {
  revision: number; action: string; request_id: string; actor_ref: string; occurred_at: string;
  document_sha256: string | null; previous_target: Pin | null; target: Pin | null;
};
export type Page<T, C = number> = { items: T[]; next_after: C | null };
export type SchemaContext = { schema: CatalogSchema; schema_sha256: string };
export type CatalogName = { catalog_id: string; name: string };
export type Resolution = { assignment_revision: number; target: Pin };
export type CopyDraft = { source_catalog_id: string; source_version: string; expected_source_revision: number;
  catalog_version: string; name: string; description: string; change_summary: string };
export type Issue = { path: string; code: string };
export type Outcome = "not-applied" | "unknown" | "not-applicable";
const MODE = "synthetic-cloud-pilot";
const CONTRACT = "ontology-cloud-pilot-v1";
const PREFIX = "/ontology-pilot/v1";
const MAX = 1_048_576;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const hash = /^[0-9a-f]{64}$/;
const id = /^[a-z][a-z0-9]*([._-][a-z0-9]+)*$/;
const version = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;
const utc = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,7})?Z$/;
const states = ["draft", "validated", "reviewed", "published", "retired"];
const actions = ["seed-draft", "copy-draft", "save-draft", "validate", "review", "publish", "retire", "assign", "unassign"];
const encoder = new TextEncoder();
type ObjectValue = Record<string, unknown>;
function object(value: unknown): ObjectValue {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("protocol");
  return value as ObjectValue;
}
function keys(value: unknown, names: string[]): ObjectValue {
  const result = object(value);
  if (Object.keys(result).length !== names.length || names.some(name => !Object.hasOwn(result, name))) throw new Error("protocol");
  return result;
}
function string(value: unknown, pattern?: RegExp, maximum = 2000): string {
  if (typeof value !== "string" || value.length > maximum || (pattern && !pattern.test(value))) throw new Error("protocol");
  return value;
}
const identifier = (value: unknown) => string(value, id, 128);
const ver = (value: unknown) => string(value, version, 128);
function revision(value: unknown, zero = false): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < (zero ? 0 : 1)) throw new Error("protocol");
  return value;
}
function list<T>(value: unknown, decode: (item: unknown) => T, maximum = 50): T[] {
  if (!Array.isArray(value) || value.length > maximum) throw new Error("protocol");
  return value.map(item => decode(item));
}
function literal<T extends string>(value: unknown, choices: readonly T[]): T {
  if (typeof value !== "string" || !choices.includes(value as T)) throw new Error("protocol");
  return value as T;
}
const nullable = <T,>(value: unknown, decode: (item: unknown) => T) => value === null ? null : decode(value);
function unique(values: string[]) { if (new Set(values).size !== values.length) throw new Error("protocol"); }
function pin(value: unknown): Pin {
  const v = keys(value, ["catalog_id", "catalog_version", "release_id", "published_revision", "release_sha256"]);
  return { catalog_id: identifier(v.catalog_id), catalog_version: ver(v.catalog_version), release_id: string(v.release_id, uuid),
    published_revision: revision(v.published_revision), release_sha256: string(v.release_sha256, hash) };
}
function summary(value: unknown, full = false): Summary {
  const names = ["catalog_id", "catalog_version", "revision", "state", "document_sha256", "release"];
  const v = keys(value, full ? [...names, "catalog", "validation", "review"] : names);
  const result: Summary = { catalog_id: identifier(v.catalog_id), catalog_version: ver(v.catalog_version),
    revision: revision(v.revision), state: literal(v.state, states) as State,
    document_sha256: string(v.document_sha256, hash), release: nullable(v.release, pin) };
  if ((result.state === "published" || result.state === "retired") !== (result.release !== null)) throw new Error("protocol");
  if (result.release && (result.release.catalog_id !== result.catalog_id || result.release.catalog_version !== result.catalog_version ||
    result.release.published_revision > result.revision || result.release.release_sha256 !== result.document_sha256)) throw new Error("protocol");
  return result;
}

// Wire admission only, driven by the unchanged packaged schema. The API remains
// the authority for reference/preservation/lifecycle validation, including saves.
const packagedSchema: unknown = JSON.parse(schemaText);
function schemaMatch(value: unknown, ruleValue: unknown): boolean {
  const rule = object(ruleValue);
  if (typeof rule.$ref === "string") {
    let target: unknown = packagedSchema;
    for (const part of rule.$ref.replace(/^#\//, "").split("/")) target = object(target)[part];
    return schemaMatch(value, target);
  }
  if (rule.const !== undefined && value !== rule.const) return false;
  if (Array.isArray(rule.enum) && !rule.enum.includes(value)) return false;
  if (Array.isArray(rule.anyOf) && !rule.anyOf.some(item => schemaMatch(value, item))) return false;
  if (Array.isArray(rule.allOf) && !rule.allOf.every(item => schemaMatch(value, item))) return false;
  if (rule.if && schemaMatch(value, rule.if) && rule.then && !schemaMatch(value, rule.then)) return false;
  const types = Array.isArray(rule.type) ? rule.type : rule.type ? [rule.type] : [];
  const type = value === null ? "null" : Array.isArray(value) ? "array" : typeof value === "object" ? "object" : typeof value;
  if (types.length && !types.includes(type)) return false;
  if (typeof value === "string") {
    if (typeof rule.maxLength === "number" && [...value].length > rule.maxLength) return false;
    if (typeof rule.minLength === "number" && [...value].length < rule.minLength) return false;
    if (typeof rule.pattern === "string" && !new RegExp(rule.pattern, "u").test(value)) return false;
  }
  if (Array.isArray(value)) {
    if (typeof rule.minItems === "number" && value.length < rule.minItems) return false;
    if (rule.uniqueItems && new Set(value.map(item => JSON.stringify(item))).size !== value.length) return false;
    if (rule.items && !value.every(item => schemaMatch(item, rule.items))) return false;
  } else if (value !== null && typeof value === "object") {
    const v = object(value);
    const properties = rule.properties ? object(rule.properties) : {};
    if (Array.isArray(rule.required) && rule.required.some(key => typeof key !== "string" || !Object.hasOwn(v, key))) return false;
    for (const [key, item] of Object.entries(v)) {
      if (rule.propertyNames && !schemaMatch(key, rule.propertyNames)) return false;
      if (Object.hasOwn(properties, key)) { if (!schemaMatch(item, properties[key])) return false; }
      else if (rule.additionalProperties === false) return false;
      else if (rule.additionalProperties && typeof rule.additionalProperties === "object" && !schemaMatch(item, rule.additionalProperties)) return false;
    }
  }
  return true;
}
/** Pure packaged-schema wire admission, shared without pilot requests/storage. */
export function matchesCatalogSchema(value: unknown): value is CatalogDocument {
  return schemaMatch(value, packagedSchema);
}
function record(value: unknown): VersionRecord {
  const base = summary(value, true);
  const v = object(value);
  if (!schemaMatch(v.catalog, packagedSchema) || encoder.encode(JSON.stringify(v.catalog)).length > 786_432) throw new Error("protocol");
  const catalog = v.catalog as CatalogDocument;
  if (catalog.catalog_id !== base.catalog_id || catalog.catalog_version !== base.catalog_version) throw new Error("protocol");
  const validation = nullable(v.validation, item => {
    const x = keys(item, ["document_sha256", "schema_sha256"]);
    return { document_sha256: string(x.document_sha256, hash), schema_sha256: string(x.schema_sha256, hash) };
  });
  const review = nullable(v.review, item => {
    const x = keys(item, ["reviewer_ref", "reviewed_at", "document_sha256"]);
    return { reviewer_ref: identifier(x.reviewer_ref), reviewed_at: string(x.reviewed_at, utc), document_sha256: string(x.document_sha256, hash) };
  });
  if (base.state === "draft" && (validation || review) || base.state === "validated" && (!validation || review) ||
      base.state === "reviewed" && (!validation || !review)) throw new Error("protocol");
  if ((base.state === "validated" || base.state === "reviewed") &&
    (validation?.document_sha256 !== base.document_sha256 || review && review.document_sha256 !== base.document_sha256)) throw new Error("protocol");
  if (!["published", "retired"].includes(base.state) && (catalog.governance.status !== "draft" ||
    catalog.governance.reviewed_by !== null || catalog.governance.reviewed_at !== null || catalog.governance.published_at !== null)) throw new Error("protocol");
  return { ...base, catalog, validation, review };
}
function assignment(value: unknown): Assignment {
  const v = keys(value, ["use_case_id", "revision", "target", "target_state"]);
  const result = { use_case_id: identifier(v.use_case_id), revision: revision(v.revision, true), target: nullable(v.target, pin),
    target_state: nullable(v.target_state, item => literal(item, ["published", "retired"] as const)) };
  if ((result.target === null) !== (result.target_state === null) || (result.target && !result.revision)) throw new Error("protocol");
  return result;
}
function event(value: unknown): HistoryEvent {
  const v = keys(value, ["revision", "action", "request_id", "actor_ref", "occurred_at", "document_sha256", "previous_target", "target"]);
  return { revision: revision(v.revision), action: literal(v.action, actions), request_id: string(v.request_id, uuid),
    actor_ref: identifier(v.actor_ref), occurred_at: string(v.occurred_at, utc), document_sha256: nullable(v.document_sha256, x => string(x, hash)),
    previous_target: nullable(v.previous_target, pin), target: nullable(v.target, pin) };
}
function page<T, C extends string | number>(value: unknown, decode: (item: unknown) => T, cursor: (value: unknown) => C): Page<T, C> {
  const v = keys(value, ["items", "next_after"]);
  return { items: list(v.items, decode), next_after: nullable(v.next_after, cursor) };
}
function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value !== null && typeof value === "object") return `{${Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${JSON.stringify(k)}:${stable(v)}`).join(",")}}`;
  return JSON.stringify(value);
}

// Small strict JSON reader: detects duplicate keys before JSON.parse could erase
// them, rejects nonfinite numbers/unpaired surrogates, and bounds nesting.
// Revision lexemes must be checked before numeric conversion can round them.
function strictJson(text: string): unknown {
  let at = 0;
  const revisionFields = new Set([
    "revision", "published_revision", "assignment_revision",
    "expected_revision", "expected_source_revision", "next_after",
  ]);
  const maximumRevision = "9007199254740991";
  const space = () => { while (/[ \r\n\t]/.test(text[at] ?? "") && at < text.length) at++; };
  function readString(): string {
    const start = at++;
    while (at < text.length) {
      const char = text[at++];
      if (char === "\\") { at++; continue; }
      if (char === '"') {
        const result: unknown = JSON.parse(text.slice(start, at));
        if (typeof result !== "string" || /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(result)) throw new Error("protocol");
        return result;
      }
    }
    throw new Error("protocol");
  }
  function read(depth: number, field?: string): unknown {
    if (depth > 32) throw new Error("protocol");
    space();
    const char = text[at];
    if (char === '"') return readString();
    if (char === "{") {
      at++; space();
      const result: ObjectValue = Object.create(null) as ObjectValue;
      if (text[at] === "}") { at++; return result; }
      while (true) {
        space(); if (text[at] !== '"') throw new Error("protocol");
        const key = readString();
        if (Object.hasOwn(result, key)) throw new Error("protocol");
        space(); if (text[at++] !== ":") throw new Error("protocol");
        result[key] = read(depth + 1, key); space();
        const next = text[at++];
        if (next === "}") return result;
        if (next !== ",") throw new Error("protocol");
      }
    }
    if (char === "[") {
      at++; space();
      const result: unknown[] = [];
      if (text[at] === "]") { at++; return result; }
      while (true) {
        result.push(read(depth + 1)); space();
        const next = text[at++];
        if (next === "]") return result;
        if (next !== ",") throw new Error("protocol");
      }
    }
    const match = /^(?:true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?)/.exec(text.slice(at));
    if (!match) throw new Error("protocol");
    const raw = match[0];
    if (field !== undefined && revisionFields.has(field) && /^[-0-9]/.test(raw)) {
      // These wire fields are nonnegative JSON integers, not decimal/exponent
      // encodings that happen to become integers after IEEE-754 conversion.
      // Compare digit strings first, so even an oversized integer cannot round
      // into an admitted revision. `field` is already JSON-unescaped above.
      if (!/^(?:0|[1-9]\d*)$/.test(raw) || raw.length > maximumRevision.length ||
        raw.length === maximumRevision.length && raw > maximumRevision) throw new Error("protocol");
    }
    at += raw.length;
    const result: unknown = JSON.parse(raw);
    if (typeof result === "number" && !Number.isFinite(result)) throw new Error("protocol");
    return result;
  }
  const result = read(0); space();
  if (at !== text.length) throw new Error("protocol");
  return result;
}
const codes: Record<number, readonly string[]> = {
  400: ["request-invalid"], 401: ["authentication-required", "token-invalid", "reauthentication-required"],
  403: ["access-denied", "origin-denied", "identity-binding-denied", "delegation-denied"], 404: ["not-found"],
  405: ["method-not-allowed"], 409: ["revision-conflict", "destination-exists", "state-conflict", "assignment-unassigned", "target-retired", "pin-mismatch"],
  413: ["request-too-large"], 415: ["media-type-unsupported"], 422: ["validation-failed"], 429: ["capacity-exceeded"],
  500: ["internal-error"], 502: ["store-result-invalid"], 503: ["identity-unavailable", "configuration-mismatch", "store-unavailable", "outcome-unknown"],
  504: ["deadline-exceeded"],
};
export class PilotError extends Error {
  constructor(public status: number, public code: string, public outcome: Outcome, public requestId = "", public issues: Issue[] = []) {
    super(code === "outcome-unknown" || outcome === "unknown"
      ? "Outcome unknown. This change may have committed. Do not submit it again. Read the current record and history, then reconcile before continuing."
      : status === 403 ? "Access denied. This workspace was cleared. Contact the operator if access is expected."
      : status === 401 ? "Sign-in expired. Workspace cleared. Sign in again."
      : status === 409 ? code === "target-retired" ? "The pinned release is retired. No active resolution or fallback is available."
        : code === "assignment-unassigned" ? "Unassigned. No fallback target." : "Stored state changed. Nothing was overwritten or retried."
      : status === 422 ? "The request was not applied. Correct the indicated fields."
      : status === 429 ? "Pilot capacity reached. No change was queued."
      : status === 404 ? "The selected admitted object was not found. No substitute was selected."
      : status === 400 || status === 413 || status === 415 ? "The request format or size was rejected. No change was applied."
      : "The cloud pilot could not complete this request. No action was retried.");
  }
}
export const safeFailure = (error: unknown) => error instanceof PilotError ? error :
  new PilotError(0, "client-protocol-failure", "not-applicable");

async function request<T>(path: string, decode: (value: unknown) => T, token: (() => Promise<string>) | null,
  method = "GET", body?: unknown, expectedStatus = 200, expectedLocation?: string): Promise<T> {
  const write = method !== "GET";
  let serialized: string | undefined;
  if (body !== undefined) {
    serialized = JSON.stringify(body);
    if (encoder.encode(serialized).length > MAX) throw new PilotError(413, "request-too-large", "not-applied");
    // Validate outbound encoding/bounds without inventing domain validation.
    try { strictJson(serialized); } catch { throw new PilotError(400, "request-invalid", "not-applied"); }
  }
  // Token acquisition is outside submission/uncertainty classification.
  const bearer = token ? await token() : null;
  let submitted = false;
  let requestId = "";
  let securityStatus = 0;
  try {
    submitted = true;
    const response = await fetch(PREFIX + path, { method, body: serialized, credentials: "omit", cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(60_000),
      headers: { Accept: "application/json", ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
        ...(serialized === undefined ? {} : { "Content-Type": "application/json" }) } });
    if (response.status === 401 || response.status === 403) securityStatus = response.status;
    const headerId = response.headers.get("X-Request-ID");
    if (headerId && uuid.test(headerId)) requestId = headerId;
    if (response.headers.get("X-Ontology-Mode") !== MODE || response.headers.get("X-Ontology-Contract") !== CONTRACT ||
      !requestId || !response.headers.get("Cache-Control")?.split(",").some(item => item.trim().toLowerCase() === "no-store") ||
      response.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() !== "application/json" ||
      response.headers.has("Content-Encoding")) throw new Error("protocol");
    const maximum = response.ok ? MAX : 8192;
    const declared = response.headers.get("Content-Length");
    if (declared !== null && (!/^\d+$/.test(declared) || Number(declared) > maximum)) throw new Error("protocol");
    if (!response.body) throw new Error("protocol");
    const reader = response.body.getReader();
    let size = 0;
    const chunks: Uint8Array[] = [];
    try {
      while (true) {
        const next = await reader.read();
        if (next.done) break;
        size += next.value.length;
        if (size > maximum) throw new Error("protocol");
        chunks.push(next.value);
      }
    } finally { await reader.cancel().catch(() => undefined); reader.releaseLock(); }
    const bytes = new Uint8Array(size);
    let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
    const parsed = strictJson(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
    const envelope = keys(parsed, ["mode", "contract", "request_id", response.ok ? "data" : "error"]);
    if (envelope.mode !== MODE || envelope.contract !== CONTRACT || envelope.request_id !== requestId) throw new Error("protocol");
    if (!response.ok) {
      const failure = keys(envelope.error, ["code", "message", "outcome", "issues"]);
      const code = literal(failure.code, codes[response.status] ?? []);
      string(failure.message); // Never render the wire message.
      const outcome = literal(failure.outcome, ["unknown", "not-applied", "not-applicable"] as const);
      const issues = list(failure.issues, item => {
        const issue = keys(item, ["path", "code"]);
        return { path: string(issue.path, /^[a-zA-Z0-9_$.[\]/-]{0,256}$/), code: string(issue.code, /^[a-zA-Z0-9_.-]{1,128}$/) };
      }, 20);
      if (write && outcome === "not-applicable" || !write && outcome !== "not-applicable" ||
        response.status === 409 && outcome === "unknown") throw new Error("protocol");
      throw new PilotError(response.status, code, code === "outcome-unknown" ? "unknown" : outcome, requestId, issues);
    }
    if (response.status !== expectedStatus || expectedLocation !== undefined && response.headers.get("Location") !== PREFIX + expectedLocation) throw new Error("protocol");
    return decode(envelope.data);
  } catch (error) {
    if (error instanceof PilotError) throw error;
    // Even an unverifiable denial invalidates protected client state. Its body
    // never becomes trusted data or a diagnosis of the particular denial.
    if (securityStatus) throw new PilotError(securityStatus, securityStatus === 401 ? "authentication-required" : "access-denied",
      write ? "unknown" : "not-applicable", requestId);
    throw new PilotError(0, write && submitted ? "outcome-unknown" : "client-protocol-failure",
      write && submitted ? "unknown" : "not-applicable", requestId);
  }
}
export function loadWebConfig(): Promise<WebConfig> {
  return request("/web-config", value => {
    const v = keys(value, ["tenant_id", "client_id", "api_scope", "authority", "redirect_uri"]);
    const config: WebConfig = { tenant_id: string(v.tenant_id, uuid), client_id: string(v.client_id, uuid),
      api_scope: string(v.api_scope, /^api:\/\/[0-9a-f-]{36}\/access_as_user$/),
      authority: string(v.authority), redirect_uri: string(v.redirect_uri) };
    if (config.authority !== `https://login.microsoftonline.us/${config.tenant_id}` ||
      config.redirect_uri !== `${window.location.origin}/auth/redirect` || window.location.protocol !== "https:" &&
      !["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname)) throw new Error("protocol");
    return config;
  }, null);
}
const segment = (value: string) => encodeURIComponent(value);
export const versionPath = (catalogId: string, catalogVersion: string) => `/catalogs/${segment(catalogId)}/versions/${segment(catalogVersion)}`;
export class PilotClient {
  constructor(private token: () => Promise<string>) {}
  capabilities() {
    return request("/capabilities", value => {
      const v = keys(value, ["catalogs", "use_case_ids", "features"]);
      const catalogs = list(v.catalogs, item => {
        const c = keys(item, ["catalog_id", "roles"]);
        const roles = list(c.roles, role => literal(role, ["editor", "reviewer", "publisher"] as const), 3);
        unique(roles); if (!roles.length) throw new Error("protocol");
        return { catalog_id: identifier(c.catalog_id), roles };
      });
      if (!catalogs.length) throw new Error("protocol");
      unique(catalogs.map(item => item.catalog_id));
      const use_case_ids = list(v.use_case_ids, identifier); unique(use_case_ids);
      const features = list(v.features, x => string(x), 3);
      if (stable([...features].sort()) !== stable(["assignment-management", "catalog-management", "history"])) throw new Error("protocol");
      return { catalogs, use_case_ids, features };
    }, this.token);
  }
  async schema() {
    const result = await request("/catalog-schema", asyncValue => {
      const v = keys(asyncValue, ["schema", "schema_sha256"]);
      if (stable(v.schema) !== stable(packagedSchema)) throw new Error("protocol");
      return { schema: v.schema as CatalogSchema, schema_sha256: string(v.schema_sha256, hash) };
    }, this.token);
    const digest = await crypto.subtle.digest("SHA-256", encoder.encode(schemaText));
    const expected = [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, "0")).join("");
    if (result.schema_sha256 !== expected) throw new PilotError(0, "client-protocol-failure", "not-applicable");
    return result;
  }
  catalogs() {
    return request("/catalogs", value => {
      const result = list(value, item => { const v = keys(item, ["catalog_id", "name"]); return { catalog_id: identifier(v.catalog_id), name: string(v.name, /\S/) }; });
      unique(result.map(item => item.catalog_id)); return result;
    }, this.token);
  }
  useCases() {
    return request("/use-cases", value => {
      const ids = list(value, item => identifier(keys(item, ["use_case_id"]).use_case_id)); unique(ids); return ids;
    }, this.token);
  }
  versions(catalogId: string, after?: string) {
    return request(`/catalogs/${segment(catalogId)}/versions?limit=50${after === undefined ? "" : `&after_version=${segment(after)}`}`, value => {
      const result = page(value, summary, ver);
      let previous = after ?? "";
      for (const item of result.items) {
        if (item.catalog_id !== catalogId || item.catalog_version <= previous) throw new Error("protocol");
        previous = item.catalog_version;
      }
      if (result.next_after !== null && (result.next_after < previous || result.next_after <= (after ?? ""))) throw new Error("protocol");
      return result;
    }, this.token);
  }
  head(catalogId: string, catalogVersion: string, historicalRevision?: number) {
    return request(versionPath(catalogId, catalogVersion) + (historicalRevision === undefined ? "" : `/revisions/${historicalRevision}`),
      value => this.boundRecord(value, catalogId, catalogVersion, historicalRevision), this.token);
  }
  private boundRecord(value: unknown, catalogId: string, catalogVersion: string, exactRevision?: number) {
    const result = record(value);
    if (result.catalog_id !== catalogId || result.catalog_version !== catalogVersion || exactRevision !== undefined && result.revision !== exactRevision) throw new Error("protocol");
    return result;
  }
  history(resource: { catalogId: string; version: string } | { useCaseId: string }, after?: number) {
    const path = "useCaseId" in resource ? `/use-cases/${segment(resource.useCaseId)}` : versionPath(resource.catalogId, resource.version);
    return request(`${path}/history?limit=50${after === undefined ? "" : `&after_revision=${after}`}`, value => {
      const result = page(value, event, revision);
      let previous = after ?? 0;
      for (const item of result.items) {
        if (item.revision <= previous || ("useCaseId" in resource ? !["assign", "unassign"].includes(item.action) : ["assign", "unassign"].includes(item.action))) throw new Error("protocol");
        previous = item.revision;
      }
      if (result.next_after !== null && (result.next_after < previous || result.next_after <= (after ?? 0))) throw new Error("protocol");
      return result;
    }, this.token);
  }
  copy(destination: string, body: CopyDraft) {
    return request(`/catalogs/${segment(destination)}/versions`, value => {
      const result = this.boundRecord(value, destination, body.catalog_version, 1);
      if (result.state !== "draft") throw new Error("protocol");
      return result;
    },
      this.token, "POST", body, 201, versionPath(destination, body.catalog_version));
  }
  save(baseline: VersionRecord, catalog: CatalogDocument) {
    return request(versionPath(baseline.catalog_id, baseline.catalog_version), value => {
      const result = this.boundRecord(value, baseline.catalog_id, baseline.catalog_version, baseline.revision + 1);
      if (result.state !== "draft") throw new Error("protocol");
      return result;
    },
    this.token, "PUT", { expected_revision: baseline.revision, catalog });
  }
  transition(baseline: VersionRecord, action: "validate" | "review" | "publish" | "retire") {
    return request(`${versionPath(baseline.catalog_id, baseline.catalog_version)}/${action}`, value => {
      const result = this.boundRecord(value, baseline.catalog_id, baseline.catalog_version, baseline.revision + 1);
      const expected = { validate: "validated", review: "reviewed", publish: "published", retire: "retired" };
      if (result.state !== expected[action]) throw new Error("protocol");
      return result;
    }, this.token, "POST", { expected_revision: baseline.revision });
  }
  assignment(useCaseId: string) {
    return request(`/use-cases/${segment(useCaseId)}/assignment`, value => {
      const result = assignment(value);
      if (result.use_case_id !== useCaseId) throw new Error("protocol");
      return result;
    }, this.token);
  }
  assign(baseline: Assignment, target: Pin | null) {
    return request(`/use-cases/${segment(baseline.use_case_id)}/${target ? "assignment" : "unassign"}`, value => {
      const result = assignment(value);
      if (result.use_case_id !== baseline.use_case_id || result.revision !== baseline.revision + 1 ||
        stable(result.target) !== stable(target) || target && result.target_state !== "published") throw new Error("protocol");
      return result;
    }, this.token, target ? "PUT" : "POST", { expected_revision: baseline.revision, ...(target ? { target } : {}) });
  }
  resolve(useCaseId: string) {
    return request(`/use-cases/${segment(useCaseId)}/resolve`, value => {
      const v = keys(value, ["assignment_revision", "target"]);
      return { assignment_revision: revision(v.assignment_revision), target: pin(v.target) };
    }, this.token);
  }
}
