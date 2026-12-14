/** Detached synthetic application data. No service, filesystem or identity client. */
import {
  canonical, compareInstants, decodeI5Json, I5_ERRORS, pageOperations, resourceKey, validInstant,
} from "./i5Client";
import type {
  ErrorCode, FixtureEnvelope, I5FixtureTransport, I5Runtime, Json, Operation, ReadIntent, RequestScope,
} from "./i5Client";

export const I5_SCENARIOS = ["baseline", "empty", "gaps", "denied", "cursor-stale", "generation-change", "cancel-late", "denied-late", "malformed"] as const;
export type Scenario = (typeof I5_SCENARIOS)[number];
export function isI5Scenario(value: string): value is Scenario {
  return I5_SCENARIOS.some(name => name === value);
}
export type TraceEntry = Readonly<{
  call_no: number; operation: Operation; resource_key: string; selector_kind: string;
  session_epoch: number; context_epoch: number; request_epoch: number;
  phase: "started" | "aborted" | "released" | "settled";
}>;
export interface Fixture {
  readonly transport: I5FixtureTransport;
  readonly runtime: I5Runtime;
  trace(): readonly TraceEntry[];
  dispose(): void;
}
export interface TestFixture extends Fixture {
  readonly controls: {
    hold(callNo: number): void;
    release(callNo: number): void;
    pending(): readonly number[];
  };
}
const controlFault = (): never => { throw new Error("Offline fixture control unavailable."); };
function ensure(value: unknown): asserts value { if (!value) controlFault(); }
type Task = { due: number; priority: "deadline" | "response"; number: number; task: () => void };
/** Test-only manual runtime. Nothing attaches this object to the browser. */
export function createI5TestRuntime(): {
  runtime: I5Runtime; nextTurn(): Promise<void>; advance(milliseconds: number): Promise<void>; dispose(): void;
} {
  let now = 0, serial = 0, disposed = false, advancing = false;
  const tasks = new Map<number, Task>();
  const runtime: I5Runtime = {
    nowMs: () => now,
    schedule(delay, priority, task) {
      ensure(!disposed && Number.isSafeInteger(delay) && delay >= 0 && delay <= 300000 && tasks.size < 1024);
      ensure(priority === "deadline" || priority === "response");
      const number = ++serial;
      tasks.set(number, { due: now + delay, priority, number, task });
      return () => { tasks.delete(number); };
    },
  };
  const turn = async (remaining: { count: number }) => {
    const snapshot = [...tasks.values()].filter(task => task.due <= now).sort((a, b) =>
      a.due - b.due || (a.priority === b.priority ? a.number - b.number : a.priority === "deadline" ? -1 : 1));
    for (const task of snapshot) {
      if (!tasks.delete(task.number)) continue;
      ensure(++remaining.count <= 4096);
      task.task();
    }
    // Drain bounded internal Promise chains before the next task snapshot.
    for (let i = 0; i < 32; i++) await Promise.resolve();
  };
  return {
    runtime,
    async nextTurn() {
      ensure(!disposed && !advancing); advancing = true;
      try { await turn({ count: 0 }); } finally { advancing = false; }
    },
    async advance(milliseconds) {
      ensure(!disposed && !advancing && Number.isSafeInteger(milliseconds) && milliseconds >= 0 && milliseconds <= 300000);
      advancing = true;
      try {
        const target = now + milliseconds, remaining = { count: 0 };
        while (true) {
          const next = Math.min(...[...tasks.values()].map(task => task.due));
          if (next > target) break;
          now = Math.max(now, next); await turn(remaining);
        }
        now = target;
      } finally { advancing = false; }
    },
    dispose() { disposed = true; tasks.clear(); },
  };
}
function browserRuntime(): { runtime: I5Runtime; dispose(): void } {
  const start = performance.now(), timers = new Set<ReturnType<typeof setTimeout>>();
  let disposed = false;
  return {
    runtime: {
      nowMs: () => Math.floor(performance.now() - start),
      schedule(delay, _priority, task) {
        ensure(!disposed && Number.isSafeInteger(delay) && delay >= 0 && delay <= 300000 && timers.size < 1024);
        const timer = setTimeout(() => { timers.delete(timer); if (!disposed) task(); }, delay);
        timers.add(timer);
        return () => { clearTimeout(timer); timers.delete(timer); };
      },
    },
    dispose() { disposed = true; for (const timer of timers) clearTimeout(timer); timers.clear(); },
  };
}

const encode = new TextEncoder();
const uid = (n: number) => `715a3b46-f4e2-44e1-a983-${n.toString(16).padStart(12, "0")}`;
const GENERATION = uid(1), ROTATED = uid(2), SOURCE = uid(3);
const CATALOGS = ["quartermaster-supply-chain", "synthetic-procurement"] as const;
const USE_CASES = ["procurement-planning", "supply-chain-impact"] as const;
const VERSIONS = ["0.1.0", "0.2.0"] as const;
const ROLES = ["supplier", "part", "program", "supplies", "requires", "direct-dependency"] as const;
const RECORDS = ROLES.map((_, i) => uid(100 + i));
const FROM = "2026-12-01T00:00:00Z", TO = "2026-12-02T00:00:00Z";
// Recorded availability, independent of effective dates and the scheduler clock:
// every offered catalog/version, assignment, binding and I1 record begins at
// checkpoint 10. Revision/correction 2 first exists at 25; current frontier=40.
// No retained state or history coverage is asserted before the imported baseline.
const BASELINE_CHECKPOINT = 10;
const CORRECTION_CHECKPOINT = 25;
const CURRENT_CHECKPOINT = 40;
/**
 * Detached copy of ontology/contracts/catalog.schema.json, format 1.0.0.
 * Kept here (not ?raw) so Node-based direct-module tests and Vite use identical
 * bytes. This is a fixture artifact, not another catalog validation authority.
 */
const schemaSource = String.raw`{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:quartermaster:ontology:catalog:1",
  "title": "Quartermaster synthetic ontology catalog",
  "description": "Definitions and source mappings, not business records, permissions or executable queries.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "catalog_id", "catalog_version", "name", "description",
    "is_synthetic", "governance", "sources", "entity_types", "relationship_types"
  ],
  "properties": {
    "$schema": { "type": "string", "format": "uri-reference" },
    "schema_version": { "const": "1.0.0" },
    "catalog_id": { "$ref": "#/$defs/id" },
    "catalog_version": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)$"
    },
    "name": { "$ref": "#/$defs/text" },
    "description": { "$ref": "#/$defs/text" },
    "is_synthetic": { "const": true },
    "governance": { "$ref": "#/$defs/governance" },
    "sources": {
      "type": "array", "minItems": 1,
      "items": { "$ref": "#/$defs/source" }
    },
    "entity_types": {
      "type": "array", "minItems": 1,
      "items": { "$ref": "#/$defs/entityType" }
    },
    "relationship_types": {
      "type": "array",
      "items": { "$ref": "#/$defs/relationshipType" }
    }
  },
  "$defs": {
    "id": {
      "type": "string", "maxLength": 128,
      "pattern": "^[a-z][a-z0-9]*([._-][a-z0-9]+)*$"
    },
    "text": {
      "type": "string", "minLength": 1, "maxLength": 2000, "pattern": "\\S"
    },
    "identifier": {
      "type": "string", "maxLength": 128,
      "pattern": "^[A-Za-z_][A-Za-z0-9_]*$"
    },
    "governance": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "status", "owner_ref", "metadata_policy_ref", "change_summary",
        "reviewed_by", "reviewed_at", "published_at"
      ],
      "properties": {
        "status": { "enum": ["draft", "published", "retired"] },
        "owner_ref": { "$ref": "#/$defs/id" },
        "metadata_policy_ref": { "$ref": "#/$defs/id" },
        "change_summary": { "$ref": "#/$defs/text" },
        "reviewed_by": { "anyOf": [{ "$ref": "#/$defs/id" }, { "type": "null" }] },
        "reviewed_at": { "type": ["string", "null"], "format": "date-time" },
        "published_at": { "type": ["string", "null"], "format": "date-time" }
      },
      "allOf": [{
        "if": { "properties": { "status": { "enum": ["published", "retired"] } } },
        "then": {
          "properties": {
            "reviewed_by": { "$ref": "#/$defs/id" },
            "reviewed_at": { "type": "string", "format": "date-time" },
            "published_at": { "type": "string", "format": "date-time" }
          }
        }
      }]
    },
    "source": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id", "description", "connection_ref", "adapter", "authentication",
        "read_only", "snapshot", "dataset_version", "calculation_version"
      ],
      "properties": {
        "id": { "$ref": "#/$defs/id" },
        "description": { "$ref": "#/$defs/text" },
        "connection_ref": { "$ref": "#/$defs/id" },
        "adapter": { "const": "fabric-sql" },
        "authentication": { "const": "delegated-user" },
        "read_only": { "const": true },
        "snapshot": {
          "type": "object",
          "additionalProperties": false,
          "required": ["column", "value"],
          "properties": {
            "column": { "$ref": "#/$defs/identifier" },
            "value": { "type": "string", "format": "date" }
          }
        },
        "dataset_version": { "$ref": "#/$defs/id" },
        "calculation_version": { "$ref": "#/$defs/id" }
      }
    },
    "property": {
      "type": "object",
      "additionalProperties": false,
      "required": ["id", "name", "description", "data_type", "nullable", "unit", "null_semantics"],
      "properties": {
        "id": { "$ref": "#/$defs/id" },
        "name": { "$ref": "#/$defs/text" },
        "description": { "$ref": "#/$defs/text" },
        "data_type": { "enum": ["string", "integer", "number", "boolean", "date", "date-time"] },
        "nullable": { "type": "boolean" },
        "unit": { "anyOf": [{ "$ref": "#/$defs/text" }, { "type": "null" }] },
        "null_semantics": { "$ref": "#/$defs/text" }
      }
    },
    "columnMap": {
      "type": "object",
      "propertyNames": { "$ref": "#/$defs/id" },
      "additionalProperties": { "$ref": "#/$defs/identifier" }
    },
    "binding": {
      "type": "object",
      "additionalProperties": false,
      "required": ["source_id", "object_schema", "object_name", "property_columns", "duplicate_policy"],
      "properties": {
        "source_id": { "$ref": "#/$defs/id" },
        "object_schema": { "$ref": "#/$defs/identifier" },
        "object_name": { "$ref": "#/$defs/identifier" },
        "property_columns": { "$ref": "#/$defs/columnMap" },
        "duplicate_policy": { "const": "collapse-identical-reject-conflicting" }
      }
    },
    "entityType": {
      "type": "object",
      "additionalProperties": false,
      "required": ["id", "name", "description", "synonyms", "grain", "key", "properties", "binding"],
      "properties": {
        "id": { "$ref": "#/$defs/id" },
        "name": { "$ref": "#/$defs/text" },
        "description": { "$ref": "#/$defs/text" },
        "synonyms": {
          "type": "array", "uniqueItems": true,
          "items": { "$ref": "#/$defs/text" }
        },
        "grain": { "$ref": "#/$defs/text" },
        "key": {
          "type": "array", "minItems": 1, "uniqueItems": true,
          "items": { "$ref": "#/$defs/id" }
        },
        "properties": {
          "type": "array", "minItems": 1,
          "items": { "$ref": "#/$defs/property" }
        },
        "binding": { "$ref": "#/$defs/binding" }
      }
    },
    "endpoint": {
      "type": "object",
      "additionalProperties": false,
      "required": ["entity_type_id", "key_columns"],
      "properties": {
        "entity_type_id": { "$ref": "#/$defs/id" },
        "key_columns": { "$ref": "#/$defs/columnMap" }
      }
    },
    "cardinality": {
      "type": "object",
      "additionalProperties": false,
      "required": ["targets_per_source", "sources_per_target"],
      "properties": {
        "targets_per_source": { "enum": ["zero-or-one", "one", "zero-or-many", "one-or-many"] },
        "sources_per_target": { "enum": ["zero-or-one", "one", "zero-or-many", "one-or-many"] }
      }
    },
    "relationshipType": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id", "name", "description", "grain", "source", "target",
        "cardinality", "properties", "binding"
      ],
      "properties": {
        "id": { "$ref": "#/$defs/id" },
        "name": { "$ref": "#/$defs/text" },
        "description": { "$ref": "#/$defs/text" },
        "grain": { "$ref": "#/$defs/text" },
        "source": { "$ref": "#/$defs/endpoint" },
        "target": { "$ref": "#/$defs/endpoint" },
        "cardinality": { "$ref": "#/$defs/cardinality" },
        "properties": {
          "type": "array",
          "items": { "$ref": "#/$defs/property" }
        },
        "binding": { "$ref": "#/$defs/binding" }
      }
    }
  }
}`;
const HOSTILE = '<img src=x onerror="globalThis.__i5Injected=true">OFFLINE-I5-INERT';
const property = (id: string, type: string, name: string) => ({
  id, name, description: `Synthetic ${name}.`, data_type: type, nullable: false, unit: null, null_semantics: "Not nullable.",
});
const binding = (columns: Record<string, string>) => ({
  source_id: "fixture-evidence", object_schema: "dbo", object_name: "qm_gold_exposure_evidence",
  property_columns: columns, duplicate_policy: "collapse-identical-reject-conflicting",
});
function catalog(catalogId: string, catalogVersion: string) {
  return {
    schema_version: "1.0.0", catalog_id: catalogId, catalog_version: catalogVersion,
    name: catalogId === CATALOGS[0] ? "Synthetic supply chain" : "Synthetic procurement",
    description: `Offline synthetic declarations. Not permission, authentication or an executed dependency answer. ${HOSTILE}`,
    is_synthetic: true,
    governance: {
      status: "published", owner_ref: "synthetic-owner", metadata_policy_ref: "synthetic-policy",
      change_summary: "Detached synthetic inspection example.", reviewed_by: "synthetic-reviewer",
      reviewed_at: "2026-12-01T00:00:00Z", published_at: "2026-12-01T00:00:00Z",
    },
    sources: [{
      id: "fixture-evidence", description: "Synthetic evidence declarations; no live connection.",
      connection_ref: "synthetic-offline", adapter: "fabric-sql", authentication: "delegated-user", read_only: true,
      snapshot: { column: "as_of_date", value: "2026-12-01" },
      dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
    }],
    entity_types: [
      { id: "supplier", name: "Supplier", description: "Synthetic supplier.", synonyms: [], grain: "One supplier.",
        key: ["supplier-id"], properties: [property("supplier-id", "string", "Supplier ID")], binding: binding({ "supplier-id": "supplier_id" }) },
      { id: "part", name: "Part", description: "Synthetic part.", synonyms: [], grain: "One part.",
        key: ["part-number"], properties: [property("part-number", "string", "Part number"), property("sole-source", "boolean", "Sole source")],
        binding: binding({ "part-number": "part_number", "sole-source": "sole_source" }) },
      { id: "program", name: "Program", description: "Synthetic program.", synonyms: [], grain: "One program.",
        key: ["program-id"], properties: [property("program-id", "string", "Program ID")], binding: binding({ "program-id": "program_id" }) },
    ],
    relationship_types: [
      { id: "supplies", name: "Supplies", description: "Synthetic supplier to part.", grain: "One supplier and part.",
        source: { entity_type_id: "supplier", key_columns: { "supplier-id": "supplier_id" } },
        target: { entity_type_id: "part", key_columns: { "part-number": "part_number" } },
        cardinality: { targets_per_source: "zero-or-many", sources_per_target: "zero-or-many" },
        properties: [], binding: binding({}) },
      { id: "requires", name: "Requires", description: "Synthetic program to part.", grain: "One program and part.",
        source: { entity_type_id: "program", key_columns: { "program-id": "program_id" } },
        target: { entity_type_id: "part", key_columns: { "part-number": "part_number" } },
        cardinality: { targets_per_source: "zero-or-many", sources_per_target: "zero-or-many" },
        properties: [property("bom-id", "string", "BOM ID"), property("bom-quantity", "integer", "BOM quantity")],
        binding: binding({ "bom-id": "bom_id", "bom-quantity": "bom_quantity" }) },
    ],
  };
}
// Synchronous SHA-256 over canonical detached artifacts; no crypto/identity/network collaborator.
function digest(value: unknown): string {
  const source = encode.encode(canonical(value));
  const length = Math.ceil((source.length + 9) / 64) * 64;
  const data = new Uint8Array(length); data.set(source); data[source.length] = 128;
  const view = new DataView(data.buffer);
  view.setUint32(length - 4, source.length * 8);
  const constants = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
  ];
  const state = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const rotate = (n: number, b: number) => (n >>> b) | (n << (32 - b));
  const words = new Int32Array(64);
  for (let block = 0; block < length; block += 64) {
    for (let i = 0; i < 16; i++) words[i] = view.getInt32(block + i * 4);
    for (let i = 16; i < 64; i++) {
      const a = words[i - 15], b = words[i - 2];
      words[i] = words[i - 16] + (rotate(a, 7) ^ rotate(a, 18) ^ (a >>> 3)) + words[i - 7] + (rotate(b, 17) ^ rotate(b, 19) ^ (b >>> 10));
    }
    let [a,b,c,d,e,f,g,h] = state;
    for (let i = 0; i < 64; i++) {
      const t = (h + (rotate(e, 6) ^ rotate(e, 11) ^ rotate(e, 25)) + ((e & f) ^ (~e & g)) + constants[i] + words[i]) | 0;
      const u = ((rotate(a, 2) ^ rotate(a, 13) ^ rotate(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      h=g; g=f; f=e; e=(d+t)|0; d=c; c=b; b=a; a=(t+u)|0;
    }
    [a,b,c,d,e,f,g,h].forEach((v, i) => { state[i] = (state[i] + v) | 0; });
  }
  return state.map(n => (n >>> 0).toString(16).padStart(8, "0")).join("");
}
type CursorState = { resource: string; generation: string; checkpoint: number; offset: number; expires: number; limit: number; historical: boolean };
type PendingCall = { release: () => void; reject: () => void; held: boolean; scenarioHeld: boolean };
export function createI5Fixture(scenario: Scenario): Fixture;
export function createI5Fixture(scenario: Scenario, options: { testRuntime: I5Runtime }): TestFixture;
export function createI5Fixture(scenario: Scenario, options?: { testRuntime: I5Runtime }): Fixture | TestFixture {
  ensure(isI5Scenario(scenario));
  const browser = options ? null : browserRuntime();
  const runtime = options?.testRuntime ?? browser!.runtime;
  const schema = decodeI5Json(encode.encode(schemaSource));
  const schemaHash = digest(schema);
  const cursors = new Map<string, CursorState>(), calls = new Map<number, PendingCall>(), holds = new Set<number>();
  const traces: TraceEntry[] = [], tasks = new Set<() => void>();
  let disposed = false, callNo = 0, cursorNo = 0, generation = GENERATION, rotateOnInit = false;
  let selectedViewSeen = false, staleSeen = false;
  const schedule = (task: () => void) => {
    let cancel = () => {};
    cancel = runtime.schedule(0, "response", () => { tasks.delete(cancel); if (!disposed) task(); });
    tasks.add(cancel);
  };
  const stamp = (n = CURRENT_CHECKPOINT) => ({ store_generation: generation, recorded_checkpoint: n });
  const catalogUid = (catalogId: string) => uid(10 + CATALOGS.indexOf(catalogId as typeof CATALOGS[number]));
  const release = (catalogId: string, catalogVersion: string) => ({
    release_uid: uid(20 + CATALOGS.indexOf(catalogId as typeof CATALOGS[number]) * 2 + VERSIONS.indexOf(catalogVersion as typeof VERSIONS[number])),
    hash_domain: "ontology-published-canonical-document-v1", release_hash: digest(catalog(catalogId, catalogVersion)),
  });
  const pin = (useCase: string, catalogId = CATALOGS[0] as string, catalogVersion = VERSIONS[0] as string) => ({
    store_generation: generation, use_case_uid: uid(30 + USE_CASES.indexOf(useCase as typeof USE_CASES[number])), use_case_id: useCase,
    assignment_revision: 1, catalog_uid: catalogUid(catalogId), catalog_id: catalogId, catalog_version: catalogVersion, ...release(catalogId, catalogVersion),
  });
  const source = {
    source_uid: SOURCE, source_id: "fixture-evidence", snapshot: { column: "as_of_date", value: "2026-12-01" },
    dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
  };
  const bound = (rev: number) => ({
    binding_uid: uid(40), binding_revision: 1, source, dataset_uid: uid(50 + rev), dataset_manifest_hash: digest({ synthetic_dataset: rev }),
    snapshot_uid: uid(60 + rev), snapshot_manifest_hash: digest({ synthetic_snapshot: rev }),
    record_contracts: ROLES.map((role, i) => ({ contract_uid: uid(70 + i), contract_version: "0.1.0", schema_hash: digest({ synthetic_record_contract: role }) })),
    calculation_code_hash: digest({ calculation: "synthetic-direct-dependency-only-v1" }),
  });
  const execution = (useCase: string, rev: number) => ({ catalog_pin: pin(useCase), bound_dataset: bound(rev) });
  const gaps = [{ code: "baseline-only", from_revision: null, to_revision: null }];
  const coverage = (history: boolean) => scenario === "gaps" && history ? { history_completeness: "baseline-only", gaps } : { history_completeness: "complete", gaps: [] };
  const recordRef = (index: number, rev: number) => ({ kind: "record", record_uid: RECORDS[index], record_revision: rev, segment_no: 1 });
  const historyEvents = (intent: ReadIntent) => {
    const useCase = "use_case_id" in intent ? intent.use_case_id : USE_CASES[1];
    return [BASELINE_CHECKPOINT, CORRECTION_CHECKPOINT, 30, 31, 32, 33, 34, 35].map((seq, i) => ({
      change_ref: uid(200 + i), change_seq: seq, recorded_at: `2026-12-13T${i < 1 ? "15" : "16"}:00:00Z`,
      action: i === 0 ? "synthetic-baseline" : "synthetic-correction", revision: i === 0 ? 1 : 2,
      content_revision: scenario === "gaps" ? null : i === 0 ? 1 : 2, actor_ref: null, origin: "mock-import",
      prior_target: i === 1 ? recordRef(4, 1) : null,
      new_target: i === 0 ? { kind: "catalog-pin", pin: pin(useCase) } :
        i === 1 ? { kind: "execution-pin", pin: execution(useCase, 2) } : recordRef(i - 2, 2),
      inspection_only: true, availability: "available", history_completeness: scenario === "gaps" ? "baseline-only" : "complete",
    }));
  };
  function envelope(status: number, value: unknown, correlation: string): FixtureEnvelope {
    return Object.freeze({
      status, headers: Object.freeze([
        ["Content-Type", "application/json"], ["Cache-Control", "no-store"],
        ["X-Ontology-Contract", "ontology-v1-proposed"], ["X-Correlation-ID", correlation],
      ] as const), body: encode.encode(canonical(value)),
    });
  }
  function error(code: ErrorCode, correlation: string, detail: Json = null) {
    return envelope(I5_ERRORS[code][0], {
      code, message: I5_ERRORS[code][1], request_id: correlation, correlation_id: correlation,
      retryable: false, outcome: "not-applicable", issues: [], issues_truncated: false, detail,
    }, correlation);
  }
  function beforeBaseline(intent: ReadIntent, correlation: string): FixtureEnvelope {
    const stub: Json = "record_uid" in intent ? {
      kind: "record", record_uid: intent.record_uid, record_revision: null, segment_no: null, availability: "unavailable",
    } : "catalog_id" in intent && "catalog_version" in intent ? {
      kind: "catalog-version", catalog_id: intent.catalog_id, catalog_version: intent.catalog_version, revision: null, availability: "unavailable",
    } : null;
    return error(intent.operation === "record" ? "effective-state-unavailable" : "history-unavailable", correlation, {
      kind: "history-availability", history_completeness: "unavailable",
      // These bounds are revision bounds, not recorded checkpoints. Do not
      // mislabel checkpoint 0..9 as a known missing revision interval.
      gaps: [{ code: "baseline-only", from_revision: null, to_revision: null }], stub,
    });
  }
  function response(intent: ReadIntent, correlation: string, firstCatalogCall: boolean): FixtureEnvelope {
    if (intent.operation === "capabilities" && rotateOnInit) { generation = ROTATED; rotateOnInit = false; cursors.clear(); }
    const selected = "selector" in intent ? intent.selector : null;
    let checkpoint = selected && "checkpoint" in selected ? selected.checkpoint :
      selected?.kind === "first" && selected.selection.kind === "checkpoint" ? selected.selection.checkpoint : CURRENT_CHECKPOINT;
    const requestedGeneration = selected && "store_generation" in selected ? selected.store_generation :
      selected?.kind === "first" && selected.selection.kind === "checkpoint" ? selected.selection.store_generation : generation;
    if (requestedGeneration !== generation || checkpoint > CURRENT_CHECKPOINT) return error("history-unavailable", correlation);
    if ("catalog_id" in intent && !CATALOGS.some(v => v === intent.catalog_id) ||
      "catalog_version" in intent && !VERSIONS.some(v => v === intent.catalog_version) ||
      "use_case_id" in intent && !USE_CASES.some(v => v === intent.use_case_id) ||
      "source_id" in intent && intent.source_id !== "fixture-evidence" ||
      "record_uid" in intent && !RECORDS.includes(intent.record_uid)) return error("resource-unavailable", correlation);
    if (checkpoint < BASELINE_CHECKPOINT) return beforeBaseline(intent, correlation);
    // Historical inspection is selected by the request, not by whether its
    // exact checkpoint happens to equal the fixture's current frontier.
    const aggregateHistorical = selected?.kind === "checkpoint";
    const common = { stamp: stamp(checkpoint), correlation_id: correlation };
    switch (intent.operation) {
      case "capabilities": return envelope(200, {
        contract: "ontology-v1-proposed", mode: "authenticated-synthetic-proposal", ...common,
        catalog_schema_versions: ["1.0.0"], registered_tools: [],
      }, correlation);
      case "catalog-schema":
        return intent.schema_version !== "1.0.0" ? error("format-unavailable", correlation) :
          envelope(200, { schema_version: "1.0.0", schema_hash: schemaHash, format_uid: uid(4), schema, ...common }, correlation);
      case "catalog": {
        if (firstCatalogCall) {
          if (scenario === "denied") return error("scope-denied", correlation);
          if (scenario === "denied-late") return error("scope-denied", correlation);
          if (scenario === "malformed") {
            const result = envelope(200, {}, correlation);
            return { ...result, body: encode.encode('{"catalog":null,"\\u0063atalog":null}') };
          }
        }
        const document = catalog(intent.catalog_id, intent.catalog_version);
        const { correlation_id: _correlation, ...catalogStamp } = common;
        return envelope(200, {
          catalog: document, catalog_uid: catalogUid(intent.catalog_id),
          version_uid: release(intent.catalog_id, intent.catalog_version).release_uid,
          revision: checkpoint < CORRECTION_CHECKPOINT ? 1 : 2, content_revision: scenario === "gaps" ? null : checkpoint < CORRECTION_CHECKPOINT ? 1 : 2,
          state: "published", current_state: scenario === "gaps" ? "retired" : "published", document_hash: digest(document),
          release: release(intent.catalog_id, intent.catalog_version), ...catalogStamp,
          inspection_only: aggregateHistorical || scenario === "gaps", ...coverage(true),
        }, correlation);
      }
      case "assignment": return envelope(200, {
        use_case_uid: pin(intent.use_case_id).use_case_uid, use_case_id: intent.use_case_id,
        assignment_revision: 1, target: pin(intent.use_case_id), state: "published",
        current_state: scenario === "gaps" ? "retired" : "published", ...common,
        inspection_only: aggregateHistorical || scenario === "gaps", history_completeness: scenario === "gaps" ? "baseline-only" : "complete",
      }, correlation);
      case "binding": return envelope(200, {
        use_case_uid: pin(intent.use_case_id).use_case_uid, source_uid: SOURCE, source_id: source.source_id,
        binding_uid: uid(40), binding_revision: 1, state: "bound", current_state: scenario === "gaps" ? "unavailable" : "bound",
        target: execution(intent.use_case_id, checkpoint < CORRECTION_CHECKPOINT ? 1 : 2), ...common, inspection_only: true,
        history_completeness: scenario === "gaps" ? "partial" : "complete",
      }, correlation);
      case "record": {
        if (scenario === "gaps") return error("history-unavailable", correlation, {
          kind: "history-availability", history_completeness: "unavailable", gaps: [{ code: "redacted", from_revision: null, to_revision: null }],
          stub: { kind: "record", record_uid: intent.record_uid, record_revision: null, segment_no: null, availability: "unavailable" },
        });
        const index = RECORDS.indexOf(intent.record_uid), s = intent.selector;
        const rev = checkpoint < CORRECTION_CHECKPOINT ? 1 : 2;
        const dataset = bound(rev);
        if (!validInstant(s.effective_at) || compareInstants(s.effective_at, FROM) < 0 || compareInstants(s.effective_at, TO) >= 0) return error("effective-state-unavailable", correlation);
        if (s.kind === "dataset" && (s.dataset_uid !== dataset.dataset_uid || s.dataset_manifest_hash !== dataset.dataset_manifest_hash)) return error("effective-state-unavailable", correlation);
        const evidence = index === 5, relationship = index === 3 || index === 4;
        const payloads = [
          { "supplier-id": "DEMO-SUP-001" }, { "part-number": "DEMO-PART-001", "sole-source": true }, { "program-id": "DEMO-PROG-001" },
          {}, { "bom-id": "DEMO-BOM-001", "bom-quantity": rev === 1 ? 2 : 3 },
          { "supplier-id": "DEMO-SUP-001", "part-number": "DEMO-PART-001", "program-id": "DEMO-PROG-001", "bom-quantity": rev === 1 ? 2 : 3, "is-synthetic": true,
            "display-window-example": {
              "hostile-text": HOSTILE,
              "long-text": "OFFLINE-I5-TEXT-START:" + "x".repeat(2200) + ":OFFLINE-I5-TEXT-END",
              "members": Object.fromEntries(Array.from({ length: 105 }, (_, i) => [`member-${String(i).padStart(3, "0")}`, i])),
              "scalar-groups": Array.from({ length: 12 }, (_, group) => Array.from({ length: 100 }, (_, i) => `scalar-${group}-${i}`)),
            } },
        ];
        return envelope(200, {
          record_uid: intent.record_uid, record_kind: evidence ? "evidence" : relationship ? "relationship" : "entity",
          record_revision: rev, source_uid: SOURCE, definition_uid: evidence ? null : uid(300 + index),
          evidence_kind: evidence ? "direct-dependency" : null,
          key: relationship ? [["source.synthetic-id", "string", "DEMO-001"], ["target.synthetic-id", "string", "DEMO-002"]] :
            [[evidence ? "bom-id" : index === 0 ? "supplier-id" : index === 1 ? "part-number" : "program-id", "string", ["DEMO-SUP-001", "DEMO-PART-001", "DEMO-PROG-001", "", "", "DEMO-BOM-001"][index]]],
          release: release(CATALOGS[0], VERSIONS[0]), contract_hash: digest({ synthetic_record_contract: ROLES[index] }), ...common,
          segment: {
            segment_no: 1, effective_from: FROM, effective_to: TO, operation: "upsert",
            snapshot_uid: dataset.snapshot_uid, ingest_uid: uid(400 + rev), calculation_uid: evidence ? uid(410 + rev) : null,
            payload: payloads[index],
            endpoints: relationship ? [{ direction: "source", entity_record_uid: RECORDS[index === 3 ? 0 : 2] }, { direction: "target", entity_record_uid: RECORDS[1] }] : [],
            input_links: evidence ? ROLES.slice(0, 5).map((role, i) => ({ record_uid: RECORDS[i], record_revision: rev, segment_no: 1, role })) : [],
          },
          historical_availability: "available", release_state_at_checkpoint: "published", current_release_state: "published",
          selected_dataset: s.kind === "dataset" ? {
            dataset_uid: dataset.dataset_uid, dataset_manifest_hash: dataset.dataset_manifest_hash, snapshot_uid: dataset.snapshot_uid,
            snapshot_manifest_hash: dataset.snapshot_manifest_hash, source_uid: SOURCE, snapshot_as_of_date: "2026-12-01",
            dataset_version: source.dataset_version, calculation_version: source.calculation_version,
            dataset_state_at_checkpoint: "sealed", current_dataset_state: "sealed",
          } : null, inspection_only: true, history_completeness: "complete", gaps: [],
        }, correlation);
      }
    }
    ensure(pageOperations.has(intent.operation) && selected && (selected.kind === "first" || selected.kind === "continue"));
    const history = intent.operation.endsWith("history"), key = resourceKey(intent);
    let offset = 0, limit = 50, historical = history;
    if (selected.kind === "continue") {
      const cursorState = cursors.get(selected.cursor);
      if (!cursorState || cursorState.resource !== key || cursorState.generation !== generation || runtime.nowMs() >= cursorState.expires) return error("cursor-stale", correlation);
      if (intent.operation === "catalog-history" && !staleSeen && (scenario === "cursor-stale" || scenario === "generation-change")) {
        staleSeen = true;
        if (scenario === "generation-change") rotateOnInit = true;
        return error(scenario === "generation-change" ? "store-generation-conflict" : "cursor-stale", correlation);
      }
      ({ offset, checkpoint, limit, historical } = cursorState);
    } else { limit = selected.limit; historical = history || selected.selection.kind === "checkpoint"; }
    // Apply availability to the resolved issuing checkpoint too, rather than
    // interpreting a cursor at the current frontier or exposing future rows.
    if (checkpoint < BASELINE_CHECKPOINT) return beforeBaseline(intent, correlation);
    const all: unknown[] = [];
    if (scenario !== "empty" || intent.operation !== "catalogs" && intent.operation !== "use-cases") {
      if (intent.operation === "catalogs") all.push(...CATALOGS.map(catalog_id => ({ catalog_id, name: catalog(catalog_id, VERSIONS[0]).name, actions: ["read", "history"] })));
      else if (intent.operation === "use-cases") all.push(...USE_CASES.map(use_case_id => ({ use_case_id, name: `Synthetic ${use_case_id}`, actions: ["read", "history"] })));
      else if (intent.operation === "versions") all.push(...VERSIONS.map(catalog_version => ({
        catalog_id: intent.catalog_id, catalog_version,
        revision: checkpoint < CORRECTION_CHECKPOINT ? 1 : 2, content_revision: checkpoint < CORRECTION_CHECKPOINT ? 1 : 2,
        state: "published", current_state: "published",
        release: release(intent.catalog_id, catalog_version),
      })));
      else if (intent.operation === "record-history") all.push(...[1, 2].map(rev => ({
        record_uid: intent.record_uid, record_revision: rev, change_seq: rev === 1 ? BASELINE_CHECKPOINT : CORRECTION_CHECKPOINT,
        recorded_at: rev === 1 ? "2026-12-13T15:00:00Z" : "2026-12-13T16:00:00Z",
        effective_ranges: [{ from: FROM, to: TO }], content_hash: null, origin: "mock-import",
        history_completeness: scenario === "gaps" ? "baseline-only" : "complete",
      })).filter(summary => summary.change_seq <= checkpoint));
      else all.push(...historyEvents(intent).filter(event => event.change_seq <= checkpoint));
    }
    // Small admitted pages deliberately make explicit continuation reachable.
    const size = Math.min(limit, intent.operation === "record-history" ? 2 : 1);
    const items = all.slice(offset, offset + size);
    let next: string | null = null;
    if (offset + items.length < all.length) {
      next = `fixture-opaque-${++cursorNo}`;
      cursors.set(next, { resource: key, generation, checkpoint, offset: offset + items.length, limit, historical, expires: runtime.nowMs() + 300000 });
    }
    return envelope(200, {
      items, next_cursor: next, stamp: stamp(checkpoint), inspection_only: historical,
      correlation_id: correlation, ...coverage(history),
    }, correlation);
  }
  const fixture: TestFixture = {
    runtime,
    transport: {
      kind: "offline-i5-fixture",
      respond(intent, scope, signal) {
        if (disposed || callNo >= 200) return Promise.reject(new Error("Offline fixture unavailable."));
        const number = ++callNo;
        const phases = new Set<TraceEntry["phase"]>();
        const trace = (phase: TraceEntry["phase"]) => {
          if (phases.has(phase)) return;
          phases.add(phase);
          traces.push(Object.freeze({ call_no: number, operation: intent.operation, resource_key: resourceKey(intent),
            selector_kind: "selector" in intent ? intent.selector.kind : "none", ...scope, phase }));
        };
        trace("started");
        const correlation = uid(1000 + number);
        const firstCatalogCall = intent.operation === "catalog" && !selectedViewSeen;
        if (firstCatalogCall) selectedViewSeen = true;
        const scenarioHeld = firstCatalogCall && (scenario === "cancel-late" || scenario === "denied-late");
        if (scenarioHeld && holds.has(number)) return Promise.reject(new Error("Offline fixture control unavailable."));
        return new Promise<FixtureEnvelope>((resolve, reject) => {
          let settled = false, queued = false;
          const settle = (deliver: boolean) => {
            if (settled || disposed && deliver) return;
            settled = true; calls.delete(number); signal.removeEventListener("abort", abort);
            if (deliver) {
              trace("released");
              try { const result = response(intent, correlation, firstCatalogCall); trace("settled"); resolve(result); }
              catch { trace("settled"); reject(new Error("Offline fixture unavailable.")); }
            } else { trace("settled"); reject(new Error("Offline fixture cancelled.")); }
          };
          const release = () => { if (!queued && !settled) { queued = true; schedule(() => settle(true)); } };
          const abort = () => {
            trace("aborted");
            if (scenarioHeld) release();
            else settle(false);
          };
          calls.set(number, { release, reject: () => settle(false), held: holds.delete(number), scenarioHeld });
          signal.addEventListener("abort", abort, { once: true });
          if (signal.aborted) abort();
          else if (!scenarioHeld && !calls.get(number)?.held) release();
        });
      },
    },
    trace: () => Object.freeze(traces.slice()),
    controls: {
      hold(number) {
        ensure(!disposed && Number.isSafeInteger(number) && number > callNo && number <= 200 && !holds.has(number));
        holds.add(number);
      },
      release(number) {
        const call = calls.get(number); ensure(!disposed && call?.held && !call.scenarioHeld);
        call.held = false; call.release();
      },
      pending: () => Object.freeze([...calls].filter(([, call]) => call.held || call.scenarioHeld).map(([number]) => number).sort((a, b) => a - b)),
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const call of [...calls.values()]) call.reject();
      for (const cancel of tasks) cancel();
      tasks.clear(); calls.clear(); holds.clear(); cursors.clear(); browser?.dispose();
    },
  };
  if (options) return fixture;
  return { runtime, transport: fixture.transport, trace: fixture.trace, dispose: fixture.dispose };
}
