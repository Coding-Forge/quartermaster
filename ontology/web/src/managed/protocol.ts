import { ManagedFailure } from "./model";
import type { Metadata, TypedField, TypedValue } from "./model";

export const PREFIX = "/ontology/v1";
export const MODE = "source-backed-managed";
export const CONTRACT = "ontology-managed-records-v1";
export const MAX_BYTES = 1_048_576;
export const guidPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
export const hashPattern = /^[0-9a-f]{64}$/;
export function demand(value: unknown): asserts value {
  if (!value) throw new Error("Invalid managed protocol");
}
export function object(value: unknown): Record<string, unknown> {
  demand(value !== null && typeof value === "object" && !Array.isArray(value));
  return value as Record<string, unknown>;
}
export function keys(value: unknown, names: readonly string[]): Record<string, unknown> {
  const result = object(value);
  demand(Object.keys(result).length === names.length && names.every(name => Object.hasOwn(result, name)));
  return result;
}
export function text(value: unknown, pattern?: RegExp, maximum = MAX_BYTES): string {
  demand(typeof value === "string" && value.length <= maximum && (!pattern || pattern.test(value)));
  return value;
}
export const guid = (value: unknown) => text(value, guidPattern);
export const hash = (value: unknown) => text(value, hashPattern);
export function counter(value: unknown, minimum = 1): number {
  demand(typeof value === "number" && Number.isSafeInteger(value) && value >= minimum);
  return value;
}
export function array<T>(value: unknown, decode: (item: unknown) => T, maximum = 100): T[] {
  demand(Array.isArray(value) && value.length <= maximum);
  return value.map(decode);
}
export function literal<const T extends string>(value: unknown, choices: readonly T[]): T {
  demand(typeof value === "string" && choices.includes(value as T));
  return value as T;
}
export const nullableText = (value: unknown) => value === null ? null : text(value);

/** JSON metadata contains safe integers only. Source numerics must remain tagged
 * strings/bits. Reject lexical decimal/exponent/oversized numbers before parsing. */
export function parseManagedJson(raw: string): Metadata {
  let at = 0;
  let nodes = 0;
  const space = () => { while (at < raw.length && /[ \t\r\n]/.test(raw[at])) at++; };
  function readString(): string {
    const start = at++;
    while (at < raw.length) {
      const char = raw[at++];
      if (char === "\\") { at++; continue; }
      if (char === '"') {
        const value: unknown = JSON.parse(raw.slice(start, at));
        demand(typeof value === "string" &&
          !/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(value));
        return value;
      }
    }
    throw new Error("Invalid JSON string");
  }
  function read(depth: number): Metadata {
    demand(depth <= 32 && ++nodes <= 65_536);
    space();
    const char = raw[at];
    if (char === '"') return readString();
    if (char === "{") {
      at++; space();
      const value: Record<string, Metadata> = Object.create(null) as Record<string, Metadata>;
      if (raw[at] === "}") { at++; return value; }
      while (true) {
        space(); demand(raw[at] === '"');
        const key = readString();
        demand(!Object.hasOwn(value, key));
        space(); demand(raw[at++] === ":");
        value[key] = read(depth + 1); space();
        const next = raw[at++];
        if (next === "}") return value;
        demand(next === ",");
      }
    }
    if (char === "[") {
      at++; space();
      const value: Metadata[] = [];
      if (raw[at] === "]") { at++; return value; }
      while (true) {
        value.push(read(depth + 1)); space();
        const next = raw[at++];
        if (next === "]") return value;
        demand(next === ",");
      }
    }
    const token = /^(?:true|false|null|-?(?:0|[1-9]\d*))/.exec(raw.slice(at))?.[0];
    demand(token !== undefined);
    at += token.length;
    if (token === "true") return true;
    if (token === "false") return false;
    if (token === "null") return null;
    demand(token !== "-0");
    const digits = token.startsWith("-") ? token.slice(1) : token;
    demand(digits.length < 16 || digits.length === 16 && digits <= "9007199254740991");
    const value = Number(token);
    demand(Number.isSafeInteger(value));
    return value;
  }
  const value = read(0); space(); demand(at === raw.length);
  return value;
}

export function typed(value: unknown, key = false): TypedValue {
  const v = object(value);
  const tag = text(v.t);
  if (tag === "null") { keys(v, ["t"]); demand(!key); return { t: "null" }; }
  if (tag === "float64") {
    keys(v, ["t", "bits"]); demand(!key);
    const bits = text(v.bits, /^[0-9a-f]{16}$/);
    // Exponent check uses integer hex only; never decodes/rounds the source value.
    demand((BigInt(`0x${bits}`) >> 52n & 0x7ffn) !== 0x7ffn);
    return { t: "float64", bits };
  }
  keys(v, ["t", "v"]);
  if (tag === "boolean") { demand(typeof v.v === "boolean"); return { t: tag, v: v.v }; }
  const content = text(v.v);
  if (tag === "integer") demand(/^(?:0|-?[1-9]\d*)$/.test(content) && content.length <= 4096);
  else if (tag === "decimal") demand(/^(?:0|-?(?:0|[1-9]\d*)(?:\.\d*[1-9])?)$/.test(content) && content !== "-0" && content.length <= 4096);
  else if (tag === "date") demand(/^\d{4}-\d\d-\d\d$/.test(content));
  else if (tag === "timestamp") demand(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{0,6}[1-9])?Z$/.test(content));
  else demand(tag === "string");
  return { t: tag as "integer" | "decimal" | "date" | "timestamp" | "string", v: content };
}
export function typedFields(value: unknown, key = false): TypedField[] {
  const result = array(value, item => {
    const v = keys(item, ["name", "value"]);
    return { name: text(v.name), value: typed(v.value, key) };
  }, 32);
  demand(new Set(result.map(item => item.name)).size === result.length);
  return result;
}
export function metadata(value: unknown): Metadata {
  // All inbound values have already passed the bounded strict JSON reader.
  return value as Metadata;
}

export async function managedRequest<T>(path: string, decode: (value: unknown) => T,
  token: (() => Promise<string>) | null, options: { body?: unknown; requestId?: string; method?: "PUT" | "POST" } = {}): Promise<T> {
  const write = options.method !== undefined;
  let body: string | undefined;
  try {
    if (write) {
      demand(options.requestId && guidPattern.test(options.requestId));
      body = JSON.stringify(options.body);
      demand(new TextEncoder().encode(body).length <= MAX_BYTES);
      parseManagedJson(body);
    }
  } catch { throw new ManagedFailure("Request encoding or size rejected before dispatch.", 0, "client-request-invalid", "not-applied"); }
  // Auth failures before dispatch are handled by the session owner, not retried.
  const bearer = token ? await token() : null;
  let securityStatus = 0;
  try {
    const response = await fetch(PREFIX + path, {
      method: options.method ?? "GET", body, credentials: "omit", cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(60_000),
      headers: { Accept: "application/json", ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
        ...(write ? { "Content-Type": "application/json", "Idempotency-Key": options.requestId! } : {}) },
    });
    if (response.status === 401 || response.status === 403) securityStatus = response.status;
    const requestId = guid(response.headers.get("X-Request-ID"));
    demand(response.headers.get("X-Ontology-Mode") === MODE && response.headers.get("X-Ontology-Contract") === CONTRACT &&
      response.headers.get("Cache-Control")?.split(",").some(item => item.trim().toLowerCase() === "no-store") &&
      response.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() === "application/json" &&
      !response.headers.has("Content-Encoding"));
    const declared = response.headers.get("Content-Length");
    demand(declared === null || /^\d+$/.test(declared) && BigInt(declared) <= BigInt(MAX_BYTES));
    demand(response.body);
    const reader = response.body.getReader();
    const chunks: Uint8Array[] = [];
    let length = 0;
    try {
      while (true) {
        const next = await reader.read();
        if (next.done) break;
        length += next.value.length; demand(length <= MAX_BYTES); chunks.push(next.value);
      }
    } finally { await reader.cancel().catch(() => undefined); reader.releaseLock(); }
    const bytes = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
    const envelope = keys(parseManagedJson(new TextDecoder("utf-8", { fatal: true }).decode(bytes)),
      ["mode", "contract", "request_id", response.ok ? "data" : "error"]);
    demand(envelope.mode === MODE && envelope.contract === CONTRACT && envelope.request_id === requestId);
    if (!response.ok) {
      const failure = keys(envelope.error, ["code", "outcome", "issues", "conflict"]);
      const code = text(failure.code, /^[a-z0-9-]{1,128}$/);
      const outcome = literal(failure.outcome, ["read", "not-applied", "unknown"]);
      demand(write ? outcome !== "read" : outcome === "read");
      const issues = array(failure.issues, item => {
        const issue = keys(item, ["path", "code"]);
        return { path: text(issue.path, undefined, 256), message: text(issue.code, undefined, 128) };
      }, 20);
      if (failure.conflict !== null) {
        const conflict = keys(failure.conflict, ["code", "outcome", "request_uuid", "expected_revision", "current_revision",
          "expected_source_manifest_hash", "current_source_manifest_hash"]);
        demand(response.status === 409 && conflict.outcome === "not-applied" && conflict.request_uuid === options.requestId);
        text(conflict.code);
        for (const field of ["expected_revision", "current_revision"]) if (conflict[field] !== null) counter(conflict[field]);
        for (const field of ["expected_source_manifest_hash", "current_source_manifest_hash"]) if (conflict[field] !== null) hash(conflict[field]);
      }
      throw new ManagedFailure(`Managed request failed (${response.status}, ${code}). No request was retried.`,
        response.status, code, outcome, issues);
    }
    demand(response.status === (options.method === "POST" ? 201 : 200));
    return decode(envelope.data);
  } catch (caught) {
    if (caught instanceof ManagedFailure) throw caught;
    throw new ManagedFailure(securityStatus ? "Session or access denied. Clear the workspace." :
      write ? "Write outcome could not be confirmed. Do not resubmit." : "Managed response unavailable or invalid.",
    securityStatus, write ? "outcome-unknown" : "client-protocol-failure", write ? "unknown" : "read");
  }
}
