import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createI5Client } from "../src/i5Client";
import { createI5Fixture, createI5TestRuntime } from "../src/i5Fixtures";

// Independent wire oracles: §14 and authenticated_contract.py, not fixture exports.
type ObjectValue = Record<string, any>;
type Client = ReturnType<typeof createI5Client>;
type Intent = Parameters<Client["read"]>[0];
type Runtime = Parameters<typeof createI5Client>[0]["runtime"];
type Envelope = { status: number; headers: [string, string][]; body: Uint8Array };
const id = (n: number) => `00000000-0000-4000-8000-${n.toString(16).padStart(12, "0")}`;
const generation = id(1), correlation = id(2), recordUid = id(3);
const hash = "a".repeat(64), otherHash = "b".repeat(64);
const domain = "ontology-published-canonical-document-v1";
const stamp = { store_generation: generation, recorded_checkpoint: 20 };
const current = { kind: "current" };
const checkpoint = { kind: "checkpoint", store_generation: generation, checkpoint: 20 };
const first = { kind: "first", selection: current, limit: 50 };
const timeline = {
  kind: "timeline", store_generation: generation, checkpoint: 20,
  effective_at: "2026-12-01T00:00:00.1234567Z",
};
const release = { release_uid: id(4), release_hash: hash, hash_domain: domain };
const catalogDocument = JSON.parse(readFileSync(
  new URL("../../contracts/fixtures/supply-chain.catalog.json", import.meta.url), "utf8",
));
const schemaDocument = JSON.parse(readFileSync(
  new URL("../../contracts/catalog.schema.json", import.meta.url), "utf8",
));
const catalogId = catalogDocument.catalog_id as string;
const version = catalogDocument.catalog_version as string;
const sourceId = catalogDocument.sources[0].id as string;
const pin = {
  store_generation: generation, use_case_uid: id(5), use_case_id: "synthetic-case",
  assignment_revision: 3, catalog_uid: id(6), catalog_id: catalogId,
  catalog_version: version, ...release,
};
const dataset = {
  binding_uid: id(7), binding_revision: 5,
  source: {
    source_uid: id(8), source_id: sourceId,
    snapshot: { column: "AsOfDate", value: "2026-12-01" },
    dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
  },
  dataset_uid: id(9), dataset_manifest_hash: hash, snapshot_uid: id(10),
  snapshot_manifest_hash: hash,
  record_contracts: [{ contract_uid: id(11), contract_version: "1.0.0", schema_hash: hash }],
  calculation_code_hash: hash,
};
const execution = { catalog_pin: pin, bound_dataset: dataset };
const event = {
  change_ref: id(12), change_seq: 10, recorded_at: "2026-12-01T00:00:00.0000001Z",
  action: "mock-import", revision: 1, content_revision: null, actor_ref: null,
  origin: "mock-import", prior_target: null,
  new_target: { kind: "record", record_uid: recordUid, record_revision: 1, segment_no: 9 },
  inspection_only: true, availability: "available", history_completeness: "baseline-only",
};
const catalogView = {
  catalog: catalogDocument, catalog_uid: id(6), version_uid: id(13),
  revision: 3, content_revision: 1, state: "draft", current_state: "draft",
  document_hash: hash, release: null, stamp, inspection_only: false,
  history_completeness: "complete", gaps: [],
};
const assignment = {
  use_case_uid: id(5), use_case_id: "synthetic-case", assignment_revision: 3, target: pin,
  state: "published", current_state: "published", stamp, inspection_only: false,
  correlation_id: correlation, history_completeness: "complete",
};
const binding = {
  use_case_uid: id(5), source_uid: id(8), source_id: sourceId,
  binding_uid: id(7), binding_revision: 5, state: "bound", current_state: "bound",
  target: execution, stamp, inspection_only: true, correlation_id: correlation,
  history_completeness: "complete",
};
const record = {
  record_uid: recordUid, record_kind: "entity", record_revision: 1, source_uid: id(8),
  definition_uid: id(14), evidence_kind: null, key: [["supplier-id", "string", "DEMO-SUP-001"]],
  release, contract_hash: hash, stamp,
  segment: {
    segment_no: 9, effective_from: "2026-12-01T00:00:00.1234567Z", effective_to: null,
    operation: "upsert", snapshot_uid: id(10), ingest_uid: id(15), calculation_uid: null,
    payload: { quantity: 2, "__proto__": null, note: "<img src=x onerror=alert(1)>" },
    endpoints: [], input_links: [],
  },
  historical_availability: "available", release_state_at_checkpoint: "published",
  current_release_state: "retired", selected_dataset: null, inspection_only: true,
  history_completeness: "complete", gaps: [], correlation_id: correlation,
};
const pageOf = (items: unknown[]) => ({
  items, next_cursor: null, stamp, inspection_only: false, correlation_id: correlation,
  history_completeness: "complete", gaps: [],
});
const historyPage = pageOf([event]);
historyPage.inspection_only = true;
const capability = {
  contract: "ontology-v1-proposed", mode: "authenticated-synthetic-proposal", stamp,
  correlation_id: correlation, catalog_schema_versions: ["1.0.0"], registered_tools: [],
};
const rows: { name: string; intent: ObjectValue; value: ObjectValue }[] = [
  { name: "capabilities", intent: { operation: "capabilities" }, value: capability },
  { name: "catalog-schema", intent: { operation: "catalog-schema", schema_version: "1.0.0" },
    value: { schema_version: "1.0.0", schema_hash: hash, format_uid: id(16),
      schema: schemaDocument, stamp, correlation_id: correlation } },
  { name: "catalogs", intent: { operation: "catalogs", selector: first },
    value: pageOf([{ catalog_id: catalogId, name: "Independent catalog", actions: ["read", "history"] }]) },
  { name: "use-cases", intent: { operation: "use-cases", selector: first },
    value: pageOf([{ use_case_id: "synthetic-case", name: "Independent case", actions: ["read", "history"] }]) },
  { name: "versions", intent: { operation: "versions", catalog_id: catalogId, selector: first },
    value: pageOf([{ catalog_id: catalogId, catalog_version: version, revision: 3,
      content_revision: null, state: "published", current_state: "retired", release }]) },
  { name: "catalog", intent: { operation: "catalog", catalog_id: catalogId, catalog_version: version,
    selector: current }, value: catalogView },
  { name: "catalog-history", intent: { operation: "catalog-history", catalog_id: catalogId,
    catalog_version: version, selector: first }, value: historyPage },
  { name: "assignment", intent: { operation: "assignment", use_case_id: "synthetic-case",
    selector: current }, value: assignment },
  { name: "assignment-history", intent: { operation: "assignment-history", use_case_id: "synthetic-case",
    selector: first }, value: historyPage },
  { name: "binding", intent: { operation: "binding", use_case_id: "synthetic-case", source_id: sourceId,
    selector: checkpoint }, value: binding },
  { name: "binding-history", intent: { operation: "binding-history", use_case_id: "synthetic-case",
    source_id: sourceId, selector: first }, value: historyPage },
  { name: "record-history", intent: { operation: "record-history", record_uid: recordUid, selector: first },
    value: { ...pageOf([{ record_uid: recordUid, record_revision: 1, change_seq: 10,
      recorded_at: "2026-12-01T00:00:00.0000001Z",
      effective_ranges: [{ from: "2026-12-01T00:00:00.1234567Z", to: null }],
      content_hash: null, origin: "mock-import", history_completeness: "complete" }]), inspection_only: true } },
  { name: "record", intent: { operation: "record", record_uid: recordUid, selector: timeline }, value: record },
];
const row = (name: string) => rows.find(item => item.name === name)!;
const copy = <T>(value: T): T => structuredClone(value);
const headers = (): [string, string][] => [
  ["Content-Type", "application/json; charset=utf-8"], ["Cache-Control", "no-store"],
  ["X-Ontology-Contract", "ontology-v1-proposed"], ["X-Correlation-ID", correlation],
];
function envelope(value: unknown, status = 200): Envelope {
  return { status, headers: headers(), body: new TextEncoder().encode(JSON.stringify(value)) };
}
function raw(text: string): Envelope {
  return { status: 200, headers: headers(), body: new TextEncoder().encode(text) };
}

// A second, independently authored runtime catches coupling to fixture clock internals.
class OracleClock implements Runtime {
  time = 0;
  sequence = 0;
  tasks: { at: number; priority: string; order: number; run: () => void; active: boolean }[] = [];
  nowMs = () => this.time;
  schedule: Runtime["schedule"] = (delay, priority, run) => {
    const task = { at: this.time + delay, priority, order: this.sequence++, run, active: true };
    this.tasks.push(task);
    return () => { task.active = false; };
  };
  async turn() {
    const due = this.tasks.filter(t => t.active && t.at <= this.time)
      .sort((a, b) => a.at - b.at || (a.priority === b.priority ? a.order - b.order
        : a.priority === "deadline" ? -1 : 1));
    for (const task of due) { if (task.active) { task.active = false; task.run(); } }
    // Drain transport, decoder and client result continuations without moving time.
    for (let i = 0; i < 12; i++) await Promise.resolve();
  }
}
const cleanup: (() => void)[] = [];
test.afterEach(() => { while (cleanup.length) cleanup.pop()!(); });
function harness(respond: (intent: Intent, scope: any, signal: AbortSignal) => Promise<Envelope>,
  clock = new OracleClock()) {
  const calls: { intent: Intent; scope: any; signal: AbortSignal }[] = [];
  const client = createI5Client({
    runtime: clock,
    transport: { kind: "offline-i5-fixture", respond: (intent, scope, signal) => {
      calls.push({ intent: copy(intent), scope: copy(scope), signal });
      return respond(intent, scope, signal);
    } },
  });
  cleanup.push(() => client.dispose());
  return { client, calls, clock };
}
async function complete(h: ReturnType<typeof harness>, ticket: ReturnType<Client["read"]>) {
  await h.clock.turn();
  return ticket.result;
}
async function decode(intent: ObjectValue, response: Envelope) {
  const h = harness(async request => request.operation === "catalog-schema" && intent.operation === "catalog" ?
    envelope(row("catalog-schema").value) : response);
  if (intent.operation === "catalog") {
    const initialized = await complete(h, h.client.read(row("catalog-schema").intent as Intent, h.client.currentContext()));
    expect(initialized.kind).toBe("success");
  }
  const ticket = h.client.read(intent as Intent, h.client.currentContext());
  const outcome = await complete(h, ticket);
  const count = intent.operation === "catalog" ? 2 : 1;
  expect(h.calls).toHaveLength(count);
  expect(outcome.scope).toEqual({ session_epoch: 1, context_epoch: 1, request_epoch: count });
  return outcome;
}
const invalid = (outcome: unknown) =>
  expect(outcome).toMatchObject({ kind: "local-error", code: "protocol-invalid" });

for (const spec of rows) {
  test(`thirteen reads / ${spec.name}: independent DTO accepted without mutation`, async () => {
    const value = copy(spec.value);
    const result = await decode(spec.intent, envelope(value));
    expect(result).toMatchObject({ kind: "success", transport: "offline-i5-fixture",
      correlation_id: correlation, value });
    expect(value).toEqual(spec.value);
  });
  test(`thirteen reads / ${spec.name}: every required root member and unknown member fail closed`, async () => {
    for (const key of Object.keys(spec.value)) {
      const missing = copy(spec.value); delete missing[key];
      invalid(await decode(spec.intent, envelope(missing)));
    }
    invalid(await decode(spec.intent, envelope({ ...spec.value, unexpected: true })));
    invalid(await decode(spec.intent, envelope(null)));
    invalid(await decode(spec.intent, envelope([spec.value])));
  });
}

const mutations: [string, string, (v: ObjectValue) => void][] = [
  ["capabilities", "legacy mode", v => { v.mode = "local-test-identities"; }],
  ["capabilities", "wire contract", v => { v.contract = "ontology-v1"; }],
  ["capabilities", "tools never registered", v => { v.registered_tools = ["execute"]; }],
  ["capabilities", "empty schema list", v => { v.catalog_schema_versions = []; }],
  ["capabilities", "duplicate schema list", v => { v.catalog_schema_versions = ["1.0.0", "1.0.0"]; }],
  ["capabilities", "nine schemas", v => { v.catalog_schema_versions = Array.from({ length: 9 }, (_, i) => `${i}.0.0`); }],
  ["capabilities", "stamp unknown", v => { v.stamp.actor = "demo-editor"; }],
  ["capabilities", "boolean checkpoint", v => { v.stamp.recorded_checkpoint = true; }],
  ["capabilities", "negative checkpoint", v => { v.stamp.recorded_checkpoint = -1; }],
  ["capabilities", "uppercase uuid", v => { v.stamp.store_generation = "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA"; }],
  ["catalog-schema", "wire alias only", v => { v.schema_ = v.schema; delete v.schema; }],
  ["catalog-schema", "uppercase hash", v => { v.schema_hash = "A".repeat(64); }],
  ["catalog-schema", "schema object", v => { v.schema = []; }],
  ["catalogs", "duplicate identities", v => { v.items.push(copy(v.items[0])); }],
  ["catalogs", "duplicate actions", v => { v.items[0].actions = ["read", "read"]; }],
  ["catalogs", "write capability", v => { v.items[0].actions = ["bind"]; }],
  ["catalogs", "identifier traversal", v => { v.items[0].catalog_id = "../catalog"; }],
  ["catalogs", "blank name", v => { v.items[0].name = " \t "; }],
  ["catalogs", "text codepoint bound", v => { v.items[0].name = "😀".repeat(2001); }],
  ["catalogs", "101 items", v => { v.items = Array.from({ length: 101 }, (_, i) =>
    ({ catalog_id: `catalog-${i}`, name: "Admitted", actions: ["read"] })); }],
  ["catalogs", "required nullable cursor", v => { delete v.next_cursor; }],
  ["catalogs", "cursor-only page", v => { v.items = []; v.next_cursor = "opaque"; }],
  ["catalogs", "cursor UTF8 bytes", v => { v.next_cursor = "😀".repeat(1025); }],
  ["catalogs", "complete with gap", v => { v.gaps = [{ code: "redacted", from_revision: null, to_revision: null }]; }],
  ["catalogs", "partial without gap", v => { v.history_completeness = "partial"; }],
  ["catalogs", "21 gaps", v => { v.history_completeness = "partial";
    v.gaps = Array.from({ length: 21 }, () => ({ code: "redacted", from_revision: null, to_revision: null })); }],
  ["catalogs", "inverted gap", v => { v.history_completeness = "partial";
    v.gaps = [{ code: "redacted", from_revision: 4, to_revision: 2 }]; }],
  ["use-cases", "unknown nested field", v => { v.items[0].grants = ["all"]; }],
  ["versions", "foreign catalog", v => { v.items[0].catalog_id = "foreign-catalog"; }],
  ["versions", "leading zero version", v => { v.items[0].catalog_version = "01.0.0"; }],
  ["versions", "content exceeds revision", v => { v.items[0].content_revision = 4; }],
  ["catalog", "body correlation forbidden", v => { v.correlation_id = correlation; }],
  ["catalog", "document resource mismatch", v => { v.catalog.catalog_id = "foreign-catalog"; }],
  ["catalog", "null content needs gaps", v => { v.content_revision = null; }],
  ["catalog", "published needs release", v => { v.state = "published"; }],
  ["catalog", "retired needs inspection", v => { v.current_state = "retired"; }],
  ["catalog-history", "future event", v => { v.items[0].change_seq = 21; }],
  ["catalog-history", "actor nullable not absent", v => { delete v.items[0].actor_ref; }],
  ["catalog-history", "bad UTC date", v => { v.items[0].recorded_at = "2026-02-29T00:00:00Z"; }],
  ["catalog-history", "UTC no rounding", v => { v.items[0].recorded_at = "2026-12-01T00:00:00.12345678Z"; }],
  ["catalog-history", "tagged target unknown", v => { v.items[0].new_target.kind = "record-link"; }],
  ["assignment", "target required nullable", v => { delete v.target; }],
  ["assignment", "target state agreement", v => { v.target = null; }],
  ["assignment", "independent revision agreement", v => { v.target.assignment_revision = 2; }],
  ["assignment", "generation agreement", v => { v.target.store_generation = id(90); }],
  ["assignment", "resource agreement", v => { v.use_case_id = "other-case"; }],
  ["assignment", "no invented gaps", v => { v.gaps = []; }],
  ["assignment", "pin hash domain", v => { v.target.hash_domain = "sha256"; }],
  ["binding", "initial identity", v => { v.binding_revision = 0; }],
  ["binding", "nested binding revision", v => { v.target.bound_dataset.binding_revision = 6; }],
  ["binding", "source identity", v => { v.target.bound_dataset.source.source_uid = id(90); }],
  ["binding", "use case identity", v => { v.target.catalog_pin.use_case_uid = id(90); }],
  ["binding", "real source date", v => { v.target.bound_dataset.source.snapshot.value = "2026-02-30"; }],
  ["binding", "duplicate contract", v => { v.target.bound_dataset.record_contracts.push(copy(v.target.bound_dataset.record_contracts[0])); }],
  ["binding", "inspection true", v => { v.inspection_only = false; }],
  ["record-history", "missing nullable hash", v => { delete v.items[0].content_hash; }],
  ["record-history", "empty half-open range", v => { v.items[0].effective_ranges =
    [{ from: "2026-12-01T00:00:00.1234567Z", to: "2026-12-01T00:00:00.1234567Z" }]; }],
  ["record-history", "2001 ranges", v => { v.items[0].effective_ranges =
    Array.from({ length: 2001 }, () => ({ from: "2026-12-01T00:00:00Z", to: null })); }],
  ["record", "foreign record", v => { v.record_uid = id(90); }],
  ["record", "record variant", v => { v.evidence_kind = "evidence"; }],
  ["record", "key bool not integer", v => { v.key = [["count", "integer", true]]; }],
  ["record", "duplicate key properties", v => { v.key.push(copy(v.key[0])); }],
  ["record", "null segment", v => { v.segment = null; }],
  ["record", "upsert payload null", v => { v.segment.payload = null; }],
  ["record", "410 required for redacted", v => { v.historical_availability = "redacted"; }],
  ["record", "timeline cannot smuggle dataset", v => { v.selected_dataset = {
    dataset_uid: id(9), dataset_manifest_hash: hash, snapshot_uid: id(10),
    snapshot_manifest_hash: hash, source_uid: id(8), snapshot_as_of_date: "2026-12-01",
    dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
    dataset_state_at_checkpoint: "sealed", current_dataset_state: "sealed",
  }; }],
  ["record", "duplicate endpoint direction", v => { v.segment.endpoints =
    [{ direction: "source", entity_record_uid: id(30) }, { direction: "source", entity_record_uid: id(31) }]; }],
  ["record", "duplicate input link", v => { const link =
    { record_uid: id(30), record_revision: 1, segment_no: 1, role: "input" };
    v.segment.input_links = [link, link]; }],
];
test("capabilities require exactly zero tools even for valid proposed execute_query_plan", async () => {
  const spec = row("capabilities");
  expect(await decode(spec.intent, envelope(spec.value))).toMatchObject({
    kind: "success", value: { registered_tools: [] },
  });
  const advertised = { ...copy(spec.value), registered_tools: ["execute_query_plan"] };
  invalid(await decode(spec.intent, envelope(advertised)));
});
for (const [name, reason, mutate] of mutations) {
  test(`strict DTO / ${name} / ${reason}`, async () => {
    const spec = row(name), value = copy(spec.value); mutate(value);
    invalid(await decode(spec.intent, envelope(value)));
  });
}

test("required nulls, zero assignment, tombstone, tagged pins and Unicode codepoint limits stay lawful", async () => {
  const unassigned = { ...assignment, assignment_revision: 0, target: null,
    state: "unassigned", current_state: "unassigned" };
  expect(await decode(row("assignment").intent, envelope(unassigned))).toMatchObject({ kind: "success", value: unassigned });
  const tombstone = copy(record);
  tombstone.historical_availability = "tombstoned";
  tombstone.segment.operation = "tombstone";
  tombstone.segment.payload = null as any;
  expect(await decode(row("record").intent, envelope(tombstone))).toMatchObject({ kind: "success", value: tombstone });
  for (const target of [{ kind: "catalog-pin", pin }, { kind: "execution-pin", pin: execution }]) {
    const value = copy(historyPage) as ObjectValue; value.items[0].new_target = target;
    expect(await decode(row("assignment-history").intent, envelope(value))).toMatchObject({ kind: "success" });
  }
  const unicode = copy(row("catalogs").value); unicode.items[0].name = "😀".repeat(2000);
  expect(await decode(row("catalogs").intent, envelope(unicode))).toMatchObject({ kind: "success" });
});

test("exact dataset is a complete explicit selector with fully matched inspection identity", async () => {
  const intent = { ...row("record").intent, selector: {
    ...timeline, kind: "dataset", dataset_uid: id(9), dataset_manifest_hash: hash,
  } };
  const value = copy(record) as ObjectValue;
  value.selected_dataset = {
    dataset_uid: id(9), dataset_manifest_hash: hash, snapshot_uid: id(10),
    snapshot_manifest_hash: hash, source_uid: id(8), snapshot_as_of_date: "2026-12-01",
    dataset_version: "quartermaster-starter-v1", calculation_version: "direct-dependency-v1",
    dataset_state_at_checkpoint: "sealed", current_dataset_state: "withdrawn",
  };
  expect(await decode(intent, envelope(value))).toMatchObject({ kind: "success", value });
  for (const mutate of [
    (v: ObjectValue) => { v.selected_dataset = null; },
    (v: ObjectValue) => { v.selected_dataset.dataset_uid = id(91); },
    (v: ObjectValue) => { v.selected_dataset.dataset_manifest_hash = otherHash; },
    (v: ObjectValue) => { v.selected_dataset.source_uid = id(91); },
    (v: ObjectValue) => { v.selected_dataset.snapshot_uid = id(91); },
    (v: ObjectValue) => { v.selected_dataset.snapshot_as_of_date = "2026-02-29"; },
    (v: ObjectValue) => { v.selected_dataset.current_dataset_state = "published"; },
    (v: ObjectValue) => { delete v.selected_dataset.snapshot_manifest_hash; },
    (v: ObjectValue) => { v.selected_dataset.permission = "execute"; },
  ]) {
    const changed = copy(value); mutate(changed);
    invalid(await decode(intent, envelope(changed)));
  }
  // Sub-millisecond precision matters: one 100 ns tick before the effective
  // interval must not be rounded into it; to is excluded, not inclusive.
  for (const effective_at of ["2026-12-01T00:00:00.1234566Z", "2026-12-02T00:00:00Z"]) {
    const bounded = copy(value); bounded.segment.effective_to = "2026-12-02T00:00:00Z";
    invalid(await decode({ ...intent, selector: { ...intent.selector, effective_at } }, envelope(bounded)));
  }
});

test("version grammar has an independent 128-character bound on both intent and DTO", async () => {
  for (const length of [128, 129]) {
    const long = `${"1".repeat(length - 4)}.0.0`;
    const intent = { ...row("catalog").intent, catalog_version: long };
    const value = copy(catalogView); value.catalog.catalog_version = long;
    if (length === 128) {
      expect(await decode(intent, envelope(value))).toMatchObject({ kind: "success" });
    } else {
      const h = harness(async () => envelope(value));
      invalid(await complete(h, h.client.read(intent as Intent, h.client.currentContext())));
      expect(h.calls).toHaveLength(0);
      const versions = copy(row("versions").value); versions.items[0].catalog_version = long;
      invalid(await decode(row("versions").intent, envelope(versions)));
    }
  }
});

function schemaJson(fragment: string) {
  const value = copy(row("catalog-schema").value);
  value.schema["x-parser-witness"] = "__I5_TEST_SCHEMA_SLOT__";
  return JSON.stringify(value).replace('"x-parser-witness":"__I5_TEST_SCHEMA_SLOT__"', `"x-parser-witness":${fragment}`);
}
const malformedJson = [
  ["duplicate escaped keys", '{"a":1,"\\u0061":2}', { a: 2 }],
  ["duplicate nested key", '{"nested":{"a":1,"\\u0061":2}}', { nested: { a: 2 } }],
  ["nonfinite", '{"x":1e309}', { x: 1 }],
  ["underflow", '{"x":1e-9999}', { x: 0.125 }],
  ["unsafe integer", '{"x":9007199254740992}', { x: 9007199254740991 }],
  ["unsafe negative", '{"x":-9007199254740992}', { x: -9007199254740991 }],
  ["unsafe exponent integer", '{"x":90071992547409920e-1}', { x: 9007199254740991 }],
  ["leading zero", '{"x":01}', { x: 1 }],
  ["NaN", '{"x":NaN}', { x: 1 }],
  ["trailing comma", '{"x":1,}', { x: 1 }],
  ["numeric token bound", `{"x":0.${"1".repeat(127)}}`, { x: 0.125 }],
] as const;
for (const [label, fragment, lawfulSchema] of malformedJson) {
  test(`raw byte parser / ${label}: otherwise valid SchemaView with lawful control`, async () => {
    const spec = row("catalog-schema");
    const control = { ...spec.value, schema: { ...schemaDocument, "x-parser-witness": lawfulSchema } };
    expect(await decode(spec.intent, envelope(control))).toMatchObject({ kind: "success", value: control });
    invalid(await decode(spec.intent, raw(schemaJson(fragment))));
  });
}
test("raw byte parser / trailing data and BOM do not mask otherwise lawful SchemaView", async () => {
  const spec = row("catalog-schema"), text = schemaJson('{"x":1}');
  expect(await decode(spec.intent, raw(text))).toMatchObject({ kind: "success" });
  invalid(await decode(spec.intent, raw(`${text} null`)));
  invalid(await decode(spec.intent, raw(`\ufeff${text}`)));
});
test("raw byte parser / exact value-and-member-name token ceiling with lawful SchemaView controls", async () => {
  // Count independently of the parser: every JSON value (including containers)
  // and every object member name is one token; punctuation is not a token.
  const tokens = (value: unknown): number => {
    if (Array.isArray(value)) return 1 + value.reduce((n, item) => n + tokens(item), 0);
    if (value !== null && typeof value === "object") {
      return 1 + Object.values(value).reduce<number>((n, item) => n + 1 + tokens(item), 0);
    }
    return 1;
  };
  const spec = row("catalog-schema");
  const value = { ...spec.value, schema: { ...schemaDocument, values: [] as number[] } };
  const available = 65536 - tokens(value);
  expect(available).toBeGreaterThan(0);
  value.schema.values = Array(available).fill(0);
  expect(tokens(value)).toBe(65536);
  expect(envelope(value).body.length).toBeLessThan(1048576);
  expect(await decode(spec.intent, envelope(value))).toMatchObject({ kind: "success", value });
  value.schema.values.push(0);
  expect(tokens(value)).toBe(65537);
  invalid(await decode(spec.intent, envelope(value)));
});
test("raw byte parser / 128-byte numeric token is lawful, 129-byte token is not", async () => {
  const spec = row("catalog-schema");
  const number128 = `0.${"1".repeat(126)}`, number129 = `${number128}1`;
  expect(number128.length).toBe(128); expect(number129.length).toBe(129);
  expect(await decode(spec.intent, raw(schemaJson(`{"x":${number128}}`)))).toMatchObject({ kind: "success" });
  invalid(await decode(spec.intent, raw(schemaJson(`{"x":${number129}}`))));
});

test("byte parser boundaries use valid schema data, not a DTO-invalid sole oracle", async () => {
  const spec = row("catalog-schema");
  const atBytes = (size: number) => {
    const v = copy(spec.value); v.schema.text = "";
    const base = JSON.stringify(v);
    v.schema.text = "a".repeat(size - new TextEncoder().encode(base).length);
    return envelope(v);
  };
  expect(await decode(spec.intent, atBytes(1048576))).toMatchObject({ kind: "success" });
  invalid(await decode(spec.intent, atBytes(1048577)));
  const utf8Control = copy(spec.value);
  utf8Control.schema["x-utf8-witness"] = "I5-UTF8-é-END";
  expect(await decode(spec.intent, envelope(utf8Control))).toMatchObject({ kind: "success", value: utf8Control });
  const bad = envelope(utf8Control);
  const start = Buffer.from(bad.body).indexOf(Buffer.from("I5-UTF8-é-END", "utf8"));
  expect(start).toBeGreaterThanOrEqual(0);
  const offset = start + new TextEncoder().encode("I5-UTF8-").length;
  expect(Array.from(bad.body.slice(offset, offset + 2))).toEqual([0xc3, 0xa9]);
  // Corrupt only the continuation byte *inside* the inert quoted string.
  // Replacement decoding would still produce valid JSON and a lawful DTO.
  bad.body[offset + 1] = 0x28;
  expect(() => new TextDecoder("utf-8", { fatal: true }).decode(bad.body)).toThrow();
  const replacementDecoded = JSON.parse(new TextDecoder("utf-8").decode(bad.body));
  expect(replacementDecoded.schema["x-utf8-witness"]).toBe("I5-UTF8-\ufffd(-END");
  expect(await decode(spec.intent, envelope(replacementDecoded))).toMatchObject({ kind: "success", value: replacementDecoded });
  invalid(await decode(spec.intent, bad));
  for (const number of ["9007199254740992", "1e309", "1e-9999", "0." + "1".repeat(128)]) {
    const text = JSON.stringify(spec.value).replace('"schema":{', `"schema":{"adversarial":${number},`);
    invalid(await decode(spec.intent, raw(text)));
  }
  const safe = copy(spec.value);
  safe.schema["x-parser-witness"] = JSON.parse('{"__proto__":{"polluted":true},"constructor":"inert","n":0.125}');
  const result = await decode(spec.intent, envelope(safe));
  expect(result).toMatchObject({ kind: "success", value: safe });
  expect(({} as ObjectValue).polluted).toBeUndefined();
  for (const containers of [31, 32]) {
    const v = copy(spec.value);
    v.schema.nested = JSON.parse("[".repeat(containers - 2) + "0" + "]".repeat(containers - 2));
    expect(await decode(spec.intent, envelope(v))).toMatchObject({ kind: "success" });
  }
  const deep = copy(spec.value);
  deep.schema.nested = JSON.parse("[".repeat(31) + "0" + "]".repeat(31));
  invalid(await decode(spec.intent, envelope(deep)));
});

const headerMutations: [string, (e: Envelope) => void][] = [
  ["missing marker", e => { e.headers = e.headers.filter(([k]) => k !== "X-Ontology-Contract"); }],
  ["wrong marker", e => { e.headers[2][1] = "local-test-identities"; }],
  ["legacy extra header", e => { e.headers.push(["X-Ontology-Mode", "local-test-identities"]); }],
  ["duplicate case-insensitive header", e => { e.headers.push(["x-correlation-id", correlation]); }],
  ["correlation mismatch", e => { e.headers[3][1] = id(99); }],
  ["correlation not UUID", e => { e.headers[3][1] = "trace-id"; }],
  ["cache marker exact", e => { e.headers[1][1] = "no-store, private"; }],
  ["content type", e => { e.headers[0][1] = "text/json"; }],
  ["charset", e => { e.headers[0][1] = "application/json; charset=utf-16"; }],
  ["CRLF header", e => { e.headers[0][1] += "\r\n"; }],
  ["NUL header", e => { e.headers[3][1] += "\0"; }],
  ["cookie", e => { e.headers.push(["Set-Cookie", "session=none"]); }],
  ["credential", e => { e.headers.push(["Authorization", "Bearer synthetic"]); }],
  ["CORS", e => { e.headers.push(["Access-Control-Allow-Origin", "*"]); }],
  ["redirect", e => { e.headers.push(["Location", "https://invalid.example"]); }],
  ["17 headers", e => { e.headers.push(...Array.from({ length: 13 }, (_, i) => [`X-${i}`, "x"] as [string, string])); }],
  ["header bytes", e => { e.headers[0][1] = "x".repeat(8193); }],
  ["204", e => { e.status = 204; }], ["redirect status", e => { e.status = 302; }],
  ["string status", e => { e.status = "200" as any; }],
];
for (const [label, mutate] of headerMutations) {
  test(`headers / ${label}`, async () => {
    const e = envelope(capability); mutate(e);
    invalid(await decode(row("capabilities").intent, e));
  });
}
test("header names are case insensitive and CatalogView has header-only correlation", async () => {
  const e = envelope(catalogView);
  e.headers = e.headers.map(([k, v]) => [k.toLowerCase(), v]);
  e.headers[3][1] = id(99);
  expect(await decode(row("catalog").intent, e)).toMatchObject({ kind: "success", correlation_id: id(99) });
});

// The complete read-only fixed catalog is duplicated intentionally as an oracle.
const errors: [string, number, string][] = [
  ["request-invalid", 400, "Invalid request."],
  ["authentication-required", 401, "Authentication required."],
  ["reauthentication-required", 401, "Reauthentication required."],
  ["scope-denied", 403, "Operation denied."], ["delegation-denied", 403, "Delegation denied."],
  ["origin-denied", 403, "Origin denied."], ["resource-unavailable", 404, "Resource unavailable."],
  ["operation-unavailable", 404, "Operation unavailable."],
  ["store-generation-conflict", 409, "Store generation changed."], ["pin-conflict", 409, "Pin changed."],
  ["binding-conflict", 409, "Binding changed."], ["cursor-stale", 409, "Cursor is stale."],
  ["history-unavailable", 410, "History unavailable."], ["history-redacted", 410, "History unavailable."],
  ["history-disposed", 410, "History unavailable."], ["effective-state-unavailable", 410, "Effective state unavailable."],
  ["format-unavailable", 410, "Format unavailable."], ["request-too-large", 413, "Request too large."],
  ["media-type-unsupported", 415, "Unsupported media type."], ["validation-failed", 422, "Validation failed."],
  ["selector-invalid", 422, "Invalid selector."], ["storage-format-unsupported", 422, "Storage format unsupported."],
  ["contract-unsupported", 422, "Contract unsupported."], ["request-budget-exceeded", 429, "Request budget exceeded."],
  ["internal-error", 500, "Internal error."], ["evidence-invalid", 502, "Invalid evidence."],
  ["integrity-mismatch", 502, "Integrity mismatch."], ["storage-unavailable", 503, "Read service unavailable."],
  ["delegation-unavailable", 503, "Delegation unavailable."], ["audit-unavailable", 503, "Audit unavailable."],
  ["authority-fenced", 503, "Authority unavailable."], ["capacity-unavailable", 503, "Capacity unavailable."],
  ["deadline-exceeded", 504, "Deadline exceeded."],
];
function errorValue(code = "scope-denied", message = "Operation denied."): ObjectValue {
  return { code, message, request_id: id(18), correlation_id: correlation, retryable: false,
    outcome: "not-applicable", issues: [], issues_truncated: false, detail: null };
}
for (const [code, status, message] of errors) {
  test(`fixed service error / ${status} ${code} never retries`, async () => {
    const value = errorValue(code, message);
    const h = harness(async () => envelope(value, status));
    const result = await complete(h, h.client.read(row("record").intent as Intent, h.client.currentContext()));
    expect(result).toMatchObject({ kind: "service-error", transport: "offline-i5-fixture", status, error: value });
    await h.clock.turn(); expect(h.calls).toHaveLength(1);
  });
}
test("405 is only the operation-unavailable exception and optional auth headers are exact", async () => {
  for (const [code, status, message, extra] of [
    ["operation-unavailable", 405, "Operation unavailable.", ["Allow", "GET"]],
    ["authentication-required", 401, "Authentication required.", ["WWW-Authenticate", "Bearer"]],
  ] as const) {
    const e = envelope(errorValue(code, message), status); e.headers.push([...extra]);
    expect(await decode(row("record").intent, e)).toMatchObject({ kind: "service-error", status });
    e.headers[e.headers.length - 1][1] += " unsafe";
    invalid(await decode(row("record").intent, e));
  }
});
test("malformed errors, issue paths, bounds and raw diagnostics never become service errors", async () => {
  const variants: ((v: ObjectValue) => void)[] = [
    v => { v.message = "<script>raw transport diagnostic</script>"; },
    v => { v.code = "write-conflict"; }, v => { v.retryable = true; },
    v => { v.outcome = "committed"; }, v => { delete v.detail; },
    v => { v.detail = "raw exception"; }, v => { v.issues_truncated = 1; },
    v => { v.issues = Array.from({ length: 21 }, () => ({ path: ["$unknown"], code: "type" })); },
    v => { v.issues = [{ path: ["payload"], code: "type" }]; },
    v => { v.issues = [{ path: [true], code: "type" }]; },
    v => { v.issues = [{ path: [-1], code: "range" }]; },
    v => { v.issues = [{ path: Array(17).fill(0), code: "type" }]; },
    v => { v.issues = [{ path: Array(16).fill(9007199254740991), code: "type" }]; },
    v => { v.message = "x".repeat(257); },
    v => { v.correlation_id = id(99); },
  ];
  for (const mutate of variants) {
    const value = errorValue(); mutate(value);
    invalid(await decode(row("record").intent, envelope(value, 403)));
  }
  for (const key of Object.keys(errorValue())) {
    const value = errorValue(); delete value[key];
    invalid(await decode(row("record").intent, envelope(value, 403)));
  }
  invalid(await decode(row("record").intent, envelope({ detail: "legacy" }, 403)));
  invalid(await decode(row("record").intent, envelope(errorValue(), 404)));
  const e = envelope(errorValue(), 403);
  e.body = new TextEncoder().encode(JSON.stringify(errorValue()) + " ".repeat(8193));
  invalid(await decode(row("record").intent, e));
});
test("error body byte ceiling is inclusive and valid maximum issues retain only safe paths", async () => {
  const value = errorValue("validation-failed", "Validation failed.");
  value.issues = Array.from({ length: 20 }, (_, i) =>
    ({ path: ["catalog_version", i], code: "format" }));
  value.issues_truncated = true;
  const text = JSON.stringify(value);
  const atBound = envelope(value, 422);
  atBound.body = new TextEncoder().encode(text + " ".repeat(8192 - new TextEncoder().encode(text).length));
  expect(await decode(row("record").intent, atBound)).toMatchObject({ kind: "service-error", error: value });
  const over = { ...atBound, body: new Uint8Array([...atBound.body, 32]) };
  invalid(await decode(row("record").intent, over));
});
test("lawful typed 410 is neither success nor absence; malformed or foreign stubs fail closed", async () => {
  const value = errorValue("history-redacted", "History unavailable.");
  value.detail = { kind: "history-availability", history_completeness: "unavailable",
    gaps: [{ code: "redacted", from_revision: null, to_revision: null }],
    stub: { kind: "record", record_uid: recordUid, record_revision: null, segment_no: null, availability: "redacted" } };
  expect(await decode(row("record").intent, envelope(value, 410))).toMatchObject({ kind: "service-error", error: value });
  for (const mutate of [
    (v: ObjectValue) => { v.detail.stub.payload = {}; },
    (v: ObjectValue) => { v.detail.stub.record_uid = id(99); },
    (v: ObjectValue) => { delete v.detail.stub.segment_no; },
    (v: ObjectValue) => { v.detail.gaps = Array(6).fill(v.detail.gaps[0]); },
    (v: ObjectValue) => { v.detail.kind = "detail"; },
  ]) {
    const v = copy(value); mutate(v);
    invalid(await decode(row("record").intent, envelope(v, 410)));
  }
});

test("closed intents reject network, actor, bearer, mutation and incomplete selectors before transport", async () => {
  const h = harness(async () => envelope(capability));
  const intents = [
    { operation: "execute" }, { operation: "identity" }, { operation: "binding-candidates" },
    ...["method", "headers", "body", "origin", "actor", "url"].map(key =>
      ({ operation: "capabilities", [key]: key === "headers" ? { Authorization: "Bearer synthetic", "X-Demo-Actor": "demo-editor" } : "arbitrary" })),
    { operation: "catalogs", selector: { kind: "first", selection: current, limit: true } },
    { operation: "catalogs", selector: { kind: "continue", cursor: "opaque", limit: 50 } },
    { operation: "catalog", catalog_id: "../bad", catalog_version: version, selector: current },
    { ...row("catalog").intent, selector: { kind: "checkpoint", checkpoint: 1 } },
    { operation: "record", record_uid: recordUid, selector: current },
    { ...row("record").intent, selector: { ...timeline, effective_at: "2026-12-01" } },
    { ...row("record").intent, selector: { ...timeline, effective_at: "2026-12-01T00:00:00+00:00" } },
    { ...row("record").intent, selector: { ...timeline, kind: "dataset", dataset_uid: id(9) } },
  ];
  for (const intent of intents) invalid(await complete(h, h.client.read(intent as Intent, h.client.currentContext())));
  expect(h.calls).toHaveLength(0);
});

test("client allocates exact lifetime epochs; same-key invalidation notices are synchronous and non-replaying", async () => {
  const h = harness(async () => envelope(capability)), c = h.client;
  const notices: any[] = [];
  const off = c.subscribe(n => notices.push(n));
  c.subscribe(() => { throw new Error("private listener diagnostic"); });
  expect(notices).toEqual([]);
  const a = c.currentContext();
  const t1 = c.read({ operation: "capabilities" }, a);
  expect(t1.scope).toEqual({ session_epoch: 1, context_epoch: 1, request_epoch: 1 });
  const b = c.replaceContext('{"catalog":null}');
  expect(c.isCurrent(a)).toBe(false); expect(c.isCurrent(b)).toBe(true);
  expect(notices).toEqual([{ context: b, reason: "context-replaced" }]);
  expect(await t1.result).toMatchObject({ kind: "local-error", code: "context-superseded" });
  const t2 = c.read({ operation: "capabilities" }, b);
  expect(t2.scope).toEqual({ session_epoch: 1, context_epoch: 2, request_epoch: 2 });
  const same = c.replaceContext('{"catalog":null}');
  expect(same).not.toBe(b);
  const reset = c.resetSession();
  const t3 = c.read({ operation: "capabilities" }, reset);
  expect(t3.scope).toEqual({ session_epoch: 2, context_epoch: 4, request_epoch: 3 });
  expect(notices.map(n => n.reason)).toEqual(["context-replaced", "context-replaced", "session-reset"]);
  off(); off(); c.dispose(); c.dispose();
  expect(notices).toHaveLength(3);
  expect(await t2.result).toMatchObject({ code: "context-superseded" });
  expect(await t3.result).toMatchObject({ code: "context-superseded" });
  expect(c.isCurrent(reset)).toBe(false);
  expect(() => c.currentContext()).toThrow();
  expect(() => c.read({ operation: "capabilities" }, reset)).toThrow();
});

test("handles/tickets are instance-owned; stale and pre-aborted reads allocate but never call transport", async () => {
  const h = harness(() => new Promise(() => {})), foreign = harness(async () => envelope(capability));
  const c = h.client, a = c.currentContext();
  expect(() => c.read({ operation: "capabilities" }, { ...a })).toThrow();
  expect(() => c.read({ operation: "capabilities" }, foreign.client.currentContext())).toThrow();
  const b = c.replaceContext("{}");
  const stale = c.read({ operation: "capabilities" }, a);
  expect(await stale.result).toMatchObject({ code: "context-superseded" });
  const signal = new AbortController(); signal.abort();
  const aborted = c.read({ operation: "capabilities" }, b, { signal: signal.signal });
  expect(await aborted.result).toMatchObject({ code: "cancelled" });
  expect(aborted.scope.request_epoch).toBe(stale.scope.request_epoch + 1);
  expect(h.calls).toHaveLength(0);
  const ticket = foreign.client.read({ operation: "capabilities" }, foreign.client.currentContext());
  expect(() => c.cancel(ticket)).toThrow();
});

for (const action of ["cancel", "signal", "replace", "reset", "dispose", "supersede"] as const) {
  test(`terminal race / ${action} wins synchronously over abort-ignoring late resolve and reject`, async () => {
    for (const rejectLate of [false, true]) {
      const deliveries: { resolve: (e: Envelope) => void; reject: (e: Error) => void }[] = [];
      const h = harness(() => new Promise((resolve, reject) => { deliveries.push({ resolve, reject }); }));
      const c = h.client, external = new AbortController();
      const ticket = c.read({ operation: "capabilities" }, c.currentContext(), { signal: external.signal });
      await h.clock.turn();
      expect(h.calls).toHaveLength(1);
      const seen: any[] = [];
      void ticket.result.then(value => seen.push(value));
      if (action === "cancel") c.cancel(ticket);
      if (action === "signal") external.abort();
      if (action === "replace") c.replaceContext("{}");
      if (action === "reset") c.resetSession();
      if (action === "dispose") c.dispose();
      let newer: ReturnType<Client["read"]> | undefined;
      if (action === "supersede") newer = c.read({ operation: "capabilities" }, c.currentContext());
      const result = await ticket.result;
      expect(result).toMatchObject({ kind: "local-error",
        code: action === "cancel" || action === "signal" ? "cancelled" : "context-superseded" });
      expect(h.calls[0].signal.aborted).toBe(true);
      c.cancel(ticket); c.cancel(ticket);
      if (rejectLate) deliveries[0].reject(new Error("DO-NOT-EXPOSE-LATE-DIAGNOSTIC"));
      else deliveries[0].resolve(envelope(capability));
      await h.clock.turn();
      expect(seen).toEqual([result]);
      expect(JSON.stringify(result)).not.toMatch(/DO-NOT|value|status|correlation_id/);
      if (newer) { c.cancel(newer); expect(await newer.result).toMatchObject({ code: "cancelled" }); }
    }
  });
}

test("60s deadline includes decoding and final settlement even if native deadline callback has not run", async () => {
  for (const at of [59999, 60000, 60001]) {
    let deliver!: (e: Envelope) => void;
    const h = harness(() => new Promise(ok => { deliver = ok; }));
    const ticket = h.client.read({ operation: "capabilities" }, h.client.currentContext());
    await h.clock.turn();
    h.clock.time = at; deliver(envelope(capability));
    const result = await ticket.result;
    expect(result).toMatchObject(at < 60000 ? { kind: "success" } : { kind: "local-error", code: "local-deadline" });
    expect(h.clock.tasks.filter(t => t.active)).toHaveLength(0);
  }
  const h = harness(() => new Promise(() => {}));
  const pending = h.client.read({ operation: "capabilities" }, h.client.currentContext());
  await h.clock.turn(); h.clock.time = 60000; await h.clock.turn();
  expect(await pending.result).toMatchObject({ code: "local-deadline" });
  expect(h.calls[0].signal.aborted).toBe(true);
});

test("deadline final check includes time spent accessing and decoding raw bytes", async () => {
  const clock = new OracleClock();
  const e = envelope(capability);
  const delayedBody = { status: 200, headers: headers(),
    get body() { clock.time = 60000; return e.body; } };
  const h = harness(async () => delayedBody, clock);
  const ticket = h.client.read({ operation: "capabilities" }, h.client.currentContext());
  expect(await complete(h, ticket)).toMatchObject({ kind: "local-error", code: "local-deadline" });
  expect(h.calls).toHaveLength(1);
});

test("external abort listener and timer are removed on success; cancellation of old ticket cannot cancel newer one", async () => {
  const external = new AbortController();
  const adds: EventListenerOrEventListenerObject[] = [], removes: EventListenerOrEventListenerObject[] = [];
  const add = external.signal.addEventListener.bind(external.signal);
  const remove = external.signal.removeEventListener.bind(external.signal);
  external.signal.addEventListener = ((type: string, listener: EventListenerOrEventListenerObject, options?: any) => {
    if (type === "abort") adds.push(listener); add(type, listener, options);
  }) as typeof external.signal.addEventListener;
  external.signal.removeEventListener = ((type: string, listener: EventListenerOrEventListenerObject, options?: any) => {
    if (type === "abort") removes.push(listener); remove(type, listener, options);
  }) as typeof external.signal.removeEventListener;
  const h = harness(async () => envelope(capability));
  const t = h.client.read({ operation: "capabilities" }, h.client.currentContext(), { signal: external.signal });
  expect((await complete(h, t)).kind).toBe("success");
  expect(adds.length).toBeGreaterThan(0);
  expect(removes).toEqual(adds);
  expect(h.clock.tasks.filter(task => task.active)).toEqual([]);
  const next = h.client.read({ operation: "capabilities" }, h.client.currentContext());
  h.client.cancel(t); external.abort();
  expect((await complete(h, next)).kind).toBe("success");
});

function fixtureHarness(scenario: Parameters<typeof createI5Fixture>[0] = "baseline") {
  const clock = createI5TestRuntime();
  const fixture = createI5Fixture(scenario, { testRuntime: clock.runtime });
  const client = createI5Client({ transport: fixture.transport, runtime: fixture.runtime });
  cleanup.push(() => { client.dispose(); fixture.dispose(); clock.dispose(); });
  return { clock, fixture, client };
}
async function fixtureRead(h: ReturnType<typeof fixtureHarness>, intent: ObjectValue) {
  const ticket = h.client.read(intent as Intent, h.client.currentContext());
  await h.clock.advance(0);
  const outcome = await ticket.result;
  expect(outcome.kind).toBe("success");
  if (outcome.kind !== "success") throw new Error("Expected admitted fixture DTO");
  return outcome.value as ObjectValue;
}
async function offeredCatalog(h: ReturnType<typeof fixtureHarness>) {
  const catalogs = await fixtureRead(h, { operation: "catalogs", selector: first });
  expect(catalogs.items.length).toBeGreaterThan(0);
  const catalog_id = catalogs.items[0].catalog_id;
  const versions = await fixtureRead(h, { operation: "versions", catalog_id, selector: first });
  expect(versions.items.length).toBeGreaterThan(0);
  return { catalog_id, catalog_version: versions.items[0].catalog_version };
}

test("manual scheduler has next-turn snapshots, deadline priority, FIFO and chronological microtask draining", async () => {
  const h = createI5TestRuntime(); cleanup.push(() => h.dispose());
  const seen: string[] = [];
  h.runtime.schedule(0, "response", () => { seen.push("response-1");
    h.runtime.schedule(0, "deadline", () => seen.push("next-turn"));
    void Promise.resolve().then(() => seen.push("microtask"));
  });
  h.runtime.schedule(0, "deadline", () => seen.push("deadline-1"));
  h.runtime.schedule(0, "deadline", () => seen.push("deadline-2"));
  const cancel = h.runtime.schedule(0, "response", () => seen.push("cancelled"));
  cancel(); cancel();
  expect(seen).toEqual([]);
  await h.nextTurn();
  expect(seen).toEqual(["deadline-1", "deadline-2", "response-1", "microtask"]);
  expect(h.runtime.nowMs()).toBe(0);
  await h.nextTurn(); expect(seen.at(-1)).toBe("next-turn");
  h.runtime.schedule(20, "response", () => seen.push(`later-${h.runtime.nowMs()}`));
  h.runtime.schedule(10, "response", () => { seen.push(`earlier-${h.runtime.nowMs()}`);
    void Promise.resolve().then(() => h.runtime.schedule(0, "response", () => seen.push("drained")));
  });
  await h.advance(20);
  expect(seen.slice(-3)).toEqual(["earlier-10", "drained", "later-20"]);
  expect(h.runtime.nowMs()).toBe(20);
});

test("manual deadline wins over a response scheduled for exactly 60000ms; explicit cancel wins before the turn", async () => {
  for (const cancelFirst of [false, true]) {
    const manual = createI5TestRuntime(); cleanup.push(() => manual.dispose());
    const client = createI5Client({ runtime: manual.runtime, transport: {
      kind: "offline-i5-fixture", respond: () => new Promise(resolve => {
        manual.runtime.schedule(60000, "response", () => resolve(envelope(capability)));
      }),
    } });
    cleanup.push(() => client.dispose());
    const ticket = client.read({ operation: "capabilities" }, client.currentContext());
    await manual.nextTurn();
    if (cancelFirst) client.cancel(ticket);
    await manual.advance(60000);
    expect(await ticket.result).toMatchObject({ kind: "local-error",
      code: cancelFirst ? "cancelled" : "local-deadline" });
  }
});

test("fixture hold/release, immutable safe traces and exact disposal own no browser hooks", async () => {
  const h = fixtureHarness();
  expect(h.fixture.runtime).toBe(h.clock.runtime);
  h.fixture.controls.hold(1);
  const ticket = h.client.read({ operation: "capabilities" }, h.client.currentContext());
  await h.clock.nextTurn();
  expect(h.fixture.controls.pending()).toEqual([1]);
  const snapshot = h.fixture.trace();
  expect(snapshot.map(t => t.phase)).toEqual(["started"]);
  h.fixture.controls.release(1);
  let settled = false; void ticket.result.then(() => { settled = true; });
  expect(settled).toBe(false);
  await h.clock.nextTurn(); expect((await ticket.result).kind).toBe("success");
  expect(snapshot.map(t => t.phase)).toEqual(["started"]);
  expect(h.fixture.trace().map(t => t.phase)).toEqual(["started", "released", "settled"]);
  for (const entry of h.fixture.trace()) {
    expect(Object.keys(entry).sort()).toEqual(["call_no", "operation", "resource_key", "selector_kind",
      "session_epoch", "context_epoch", "request_epoch", "phase"].sort());
    expect(JSON.stringify(entry)).not.toMatch(/cursor|Bearer|payload|demo-editor/);
  }
  expect(() => h.fixture.controls.release(1)).toThrow();
  h.fixture.controls.hold(2);
  const pending = h.client.read({ operation: "capabilities" }, h.client.currentContext());
  await h.clock.nextTurn();
  h.client.dispose(); h.fixture.dispose(); h.fixture.dispose();
  expect(await pending.result).toMatchObject({ code: "context-superseded" });
  expect(() => h.fixture.controls.hold(3)).toThrow();
});

for (const scenario of ["cancel-late", "denied-late"] as const) {
  test(`fixture ${scenario}: abort precedes next-turn stale buffer release`, async () => {
    const h = fixtureHarness(scenario), identity = await offeredCatalog(h);
    const ticket = h.client.read({ operation: "catalog", ...identity, selector: current } as Intent, h.client.currentContext());
    await h.clock.nextTurn();
    const before = h.fixture.trace().filter(t => t.operation === "catalog");
    expect(before.map(t => t.phase)).toEqual(["started"]);
    h.client.cancel(ticket);
    expect(await ticket.result).toMatchObject({ code: "cancelled" });
    expect(h.fixture.trace().filter(t => t.operation === "catalog").map(t => t.phase)).toEqual(["started", "aborted"]);
    await h.clock.nextTurn();
    expect(h.fixture.trace().filter(t => t.operation === "catalog").map(t => t.phase))
      .toEqual(["started", "aborted", "released", "settled"]);
    expect(await ticket.result).toMatchObject({ code: "cancelled" });
  });
}

test("shared clock cursor TTL is bounded by five minutes without renewal or first-page retry", async () => {
  // §14 specifies TTL <=300000, not a mandatory TTL of exactly 300000.
  for (const elapsed of [0, 300000]) {
    const h = fixtureHarness(), identity = await offeredCatalog(h);
    const history = await fixtureRead(h, { operation: "catalog-history", ...identity, selector: first });
    expect(typeof history.next_cursor).toBe("string");
    await h.clock.advance(elapsed);
    const before = h.fixture.trace().filter(t => t.phase === "started").length;
    const ticket = h.client.read({ operation: "catalog-history", ...identity,
      selector: { kind: "continue", cursor: history.next_cursor } } as Intent, h.client.currentContext());
    await h.clock.advance(0);
    expect(await ticket.result).toMatchObject(elapsed < 300000 ? { kind: "success" } :
      { kind: "service-error", status: 409, error: { code: "cursor-stale" } });
    expect(h.fixture.trace().filter(t => t.phase === "started")).toHaveLength(before + 1);
  }
});

test("context/session invalidation and foreign resource cannot transfer an owned cursor", async () => {
  for (const change of ["context", "same-key", "session", "resource", "client"] as const) {
    const initial = copy(row("catalogs").value); initial.next_cursor = "private-issued-cursor";
    const h = harness(async () => envelope(initial));
    const context = h.client.currentContext();
    expect((await complete(h, h.client.read(row("catalogs").intent as Intent, context))).kind).toBe("success");
    let active = context, c = h.client;
    if (change === "context") active = c.replaceContext('{"catalog":"changed"}');
    if (change === "same-key") active = c.replaceContext("{}");
    if (change === "session") active = c.resetSession();
    const another = harness(async () => envelope(initial));
    if (change === "client") { c = another.client; active = c.currentContext(); }
    const intent = { operation: change === "resource" ? "use-cases" : "catalogs",
      selector: { kind: "continue", cursor: initial.next_cursor } };
    // Unknown continuation ownership is a local control fault or local rejection,
    // never a forwarded request to test whether a foreign resource admits it.
    let outcome: unknown;
    try { outcome = await complete(change === "client" ? another : h, c.read(intent as Intent, active)); }
    catch (error) { expect((error as Error).message).not.toContain(initial.next_cursor); }
    if (outcome) expect(outcome).toMatchObject({ kind: "local-error" });
    expect(h.calls).toHaveLength(1); expect(another.calls).toHaveLength(0);
  }
});

async function assertContinuationLocallyRejected(h: ReturnType<typeof harness>, context: ReturnType<Client["currentContext"]>, cursor: string) {
  // Both documented local-control faults and local-error outcomes are acceptable;
  // neither may expose a service response or forward the invalidated cursor.
  try {
    const outcome = await complete(h, h.client.read({ operation: "catalogs", selector: { kind: "continue", cursor } }, context));
    expect(outcome).toMatchObject({ kind: "local-error" });
    expect(outcome).not.toHaveProperty("value");
    expect(outcome).not.toHaveProperty("status");
  } catch (error) {
    // Do not catch assertion failures as if they were lawful control rejection.
    if (!(error instanceof Error) || error.name !== "Error") throw error;
    expect(error.message).toMatch(/^Offline .* (?:control|inspection) unavailable\.$/);
    expect(error.message).not.toContain(cursor);
  }
}
for (const change of ["checkpoint", "generation", "coverage", "ordering", "repeat-cursor", "empty", "foreign-resource",
  "denial", "stale"] as const) {
  test(`continuation / ${change} clears chain rather than merging or retrying`, async () => {
    const initial = copy(row("catalogs").value); initial.next_cursor = "opaque-private-token";
    const next = copy(initial);
    next.next_cursor = null;
    next.items = [{ catalog_id: "zz-next", name: "Next", actions: ["read"] }];
    if (change === "checkpoint") next.stamp.recorded_checkpoint++;
    if (change === "generation") next.stamp.store_generation = id(99);
    if (change === "coverage") { next.history_completeness = "partial";
      next.gaps = [{ code: "redacted", from_revision: null, to_revision: null }]; }
    if (change === "ordering") next.items = copy(initial.items);
    if (change === "repeat-cursor") next.next_cursor = initial.next_cursor;
    if (change === "empty") next.items = [];
    if (change === "foreign-resource") next.items = [{ use_case_id: "other", name: "No", actions: ["read"] }];
    const renewed = copy(initial); renewed.next_cursor = "explicit-new-chain-token";
    const finalPage = copy(row("catalogs").value);
    finalPage.items = [{ catalog_id: "zz-next", name: "Explicit fresh continuation", actions: ["read"] }];
    const failure = change === "denial" ? envelope(errorValue(), 403) :
      change === "stale" ? envelope(errorValue("cursor-stale", "Cursor is stale."), 409) : envelope(next);
    const scripted = [envelope(initial), failure, envelope(renewed), envelope(finalPage)];
    let n = 0;
    const h = harness(async () => {
      expect(n).toBeLessThan(scripted.length);
      return scripted[n++];
    });
    const context = h.client.currentContext();
    expect((await complete(h, h.client.read(row("catalogs").intent as Intent, context))).kind).toBe("success");
    const outcome = await complete(h, h.client.read({ operation: "catalogs", selector: {
      kind: "continue", cursor: initial.next_cursor,
    } } as Intent, context));
    expect(outcome.kind).not.toBe("success");
    expect(h.calls).toHaveLength(2);
    expect(h.calls[1].intent).toEqual({ operation: "catalogs", selector: {
      kind: "continue", cursor: initial.next_cursor,
    } });
    if (change === "denial" || change === "stale") {
      expect(outcome).toMatchObject({ kind: "service-error", status: change === "denial" ? 403 : 409,
        error: { code: change === "denial" ? "scope-denied" : "cursor-stale" } });
    } else invalid(outcome);
    // Actually reuse the failed chain. A client retaining the cursor would make
    // an illegal third call and consume the next scripted successful response.
    await assertContinuationLocallyRejected(h, context, initial.next_cursor);
    expect(h.calls, "failed continuation must be invalidated before another read").toHaveLength(2);
    expect(n).toBe(2);
    const fresh = await complete(h, h.client.read(row("catalogs").intent as Intent, context));
    expect(fresh).toMatchObject({ kind: "success", value: renewed });
    expect(h.calls).toHaveLength(3);
    const resumed = await complete(h, h.client.read({ operation: "catalogs", selector: {
      kind: "continue", cursor: renewed.next_cursor,
    } }, context));
    expect(resumed).toMatchObject({ kind: "success", value: finalPage });
    expect(h.calls).toHaveLength(4);
    expect(h.calls[2].intent).toEqual(row("catalogs").intent);
    expect(h.calls[3].intent).toEqual({ operation: "catalogs", selector: {
      kind: "continue", cursor: renewed.next_cursor,
    } });
  });
}

test("fixture failure is fixed local text, no fallback transport, retry, or service impersonation", async () => {
  const h = harness(async () => { throw new Error("PRIVATE-CONNECTION-DIAGNOSTIC"); });
  const outcome = await complete(h, h.client.read({ operation: "capabilities" }, h.client.currentContext()));
  expect(outcome).toEqual({ kind: "local-error", scope: { session_epoch: 1, context_epoch: 1, request_epoch: 1 },
    code: "fixture-unavailable" });
  await h.clock.turn(); expect(h.calls).toHaveLength(1);
});

test("unknown cursor and wrong-resource cursor are local rejections before any transport probe", async () => {
  const h = harness(async () => envelope(row("catalogs").value));
  await assertContinuationLocallyRejected(h, h.client.currentContext(), "never-issued-private-cursor");
  expect(h.calls).toHaveLength(0);
  const page = copy(row("catalogs").value); page.next_cursor = "private-catalogs-only";
  const other = harness(async () => envelope(page));
  expect(await complete(other, other.client.read(row("catalogs").intent as Intent, other.client.currentContext()))).toMatchObject({ kind: "success" });
  const rejected = await complete(other, other.client.read({ operation: "use-cases",
    selector: { kind: "continue", cursor: page.next_cursor } }, other.client.currentContext()));
  invalid(rejected);
  expect(other.calls).toHaveLength(1);
});

test("exact numeric integers cannot be manufactured by IEEE rounding in checkpoint, revision or typed key", async () => {
  for (const target of ["checkpoint", "revision", "typed-key"] as const) {
    const spec = target === "checkpoint" ? row("capabilities") : row("record");
    const control = copy(spec.value);
    if (target === "checkpoint") control.stamp.recorded_checkpoint = 1;
    if (target === "typed-key") control.key = [["count", "integer", 1]];
    expect(await decode(spec.intent, envelope(control))).toMatchObject({ kind: "success", value: control });
    const text = JSON.stringify(control);
    const changed = target === "checkpoint" ? text.replace('"recorded_checkpoint":1', '"recorded_checkpoint":0.99999999999999999') :
      target === "revision" ? text.replace('"record_revision":1', '"record_revision":0.99999999999999999') :
        text.replace('["count","integer",1]', '["count","integer",0.99999999999999999]');
    expect(changed).not.toBe(text);
    invalid(await decode(spec.intent, raw(changed)));
  }
});

for (const continuation of [false, true]) {
  test(`requested page limit is enforced below global 100 / ${continuation ? "continuation" : "first"}`, async () => {
    const intent = { operation: "catalogs", selector: { ...first, limit: 1 } } as Intent;
    const initial = copy(row("catalogs").value);
    initial.next_cursor = "private-limit-one";
    const over = { ...copy(initial), next_cursor: null, items: [
      { catalog_id: "yy-next", name: "One", actions: ["read"] },
      { catalog_id: "zz-next", name: "Two", actions: ["read"] },
    ] };
    let call = 0;
    const h = harness(async () => envelope(continuation && call++ === 0 ? initial : over));
    if (continuation) expect(await complete(h, h.client.read(intent, h.client.currentContext()))).toMatchObject({ kind: "success" });
    const selected = continuation ? { operation: "catalogs", selector: { kind: "continue", cursor: initial.next_cursor } } : intent;
    invalid(await complete(h, h.client.read(selected as Intent, h.client.currentContext())));
    expect(h.calls).toHaveLength(continuation ? 2 : 1);
    const lawful = harness(async () => envelope({ ...over, items: over.items.slice(0, 1) }));
    expect(await complete(lawful, lawful.client.read(intent, lawful.client.currentContext()))).toMatchObject({ kind: "success" });
  });
}

test("never-started tickets remove both queued starts and deadlines across cancellation, invalidation and disposal", async () => {
  for (const action of ["cancel", "replace", "reset", "dispose"] as const) {
    const h = harness(async () => envelope(capability));
    const ticket = h.client.read({ operation: "capabilities" }, h.client.currentContext());
    expect(h.clock.tasks.filter(t => t.active).map(t => t.priority).sort()).toEqual(["deadline", "response"]);
    if (action === "cancel") h.client.cancel(ticket);
    if (action === "replace") h.client.replaceContext("{}");
    if (action === "reset") h.client.resetSession();
    if (action === "dispose") h.client.dispose();
    expect(await ticket.result).toMatchObject({ kind: "local-error", code: action === "cancel" ? "cancelled" : "context-superseded" });
    expect(h.clock.tasks.filter(t => t.active)).toEqual([]);
    await h.clock.turn(); expect(h.calls).toHaveLength(0);
  }
  const manual = createI5TestRuntime(); cleanup.push(() => manual.dispose());
  const calls: Intent[] = [];
  const client = createI5Client({ runtime: manual.runtime, transport: { kind: "offline-i5-fixture",
    respond: async intent => { calls.push(intent); return envelope(capability); } } });
  cleanup.push(() => client.dispose());
  // Exceeds runtime queue capacity if obsolete zero-delay work is retained.
  for (let i = 0; i < 1100; i++) {
    const t = client.read({ operation: "capabilities" }, client.currentContext()); client.cancel(t);
    expect(await t.result).toMatchObject({ code: "cancelled" });
  }
  const final = client.read({ operation: "capabilities" }, client.currentContext());
  await manual.advance(0);
  expect(await final.result).toMatchObject({ kind: "success" });
  expect(calls).toHaveLength(1);
});

test("scheduler failures terminate exactly once with no queued start/deadline leak", async () => {
  for (const failAt of [1, 2]) {
    const clock = new OracleClock(), schedule = clock.schedule;
    let calls = 0;
    clock.schedule = (delay, priority, callback) => {
      if (++calls === failAt) throw new Error("PRIVATE-SCHEDULER-FAILURE");
      return schedule(delay, priority, callback);
    };
    const h = harness(async () => envelope(capability), clock);
    const ticket = h.client.read({ operation: "capabilities" }, h.client.currentContext());
    const results: unknown[] = []; void ticket.result.then(value => results.push(value));
    expect(await ticket.result).toMatchObject({ kind: "local-error", code: "fixture-unavailable" });
    await clock.turn();
    expect(results).toHaveLength(1);
    expect(clock.tasks.filter(t => t.active)).toEqual([]);
    expect(h.calls).toHaveLength(0);
  }
});

test("history target pins are scoped to requested use case/source but lawful catalog reassignment is allowed", async () => {
  for (const operation of ["assignment-history", "binding-history"]) {
    const spec = row(operation);
    const lawful = copy(spec.value);
    const changedPin = { ...pin, catalog_id: "reassigned-catalog", catalog_uid: id(90),
      catalog_version: "2.0.0", release_uid: id(91), release_hash: otherHash };
    lawful.items[0].new_target = operation === "assignment-history" ?
      { kind: "catalog-pin", pin: changedPin } :
      { kind: "execution-pin", pin: { catalog_pin: changedPin, bound_dataset: copy(dataset) } };
    expect(await decode(spec.intent, envelope(lawful))).toMatchObject({ kind: "success" });
    const foreignCase = copy(lawful);
    const nestedPin = operation === "assignment-history" ? foreignCase.items[0].new_target.pin :
      foreignCase.items[0].new_target.pin.catalog_pin;
    nestedPin.use_case_id = "foreign-case";
    nestedPin.use_case_uid = id(92);
    invalid(await decode(spec.intent, envelope(foreignCase)));
    if (operation === "binding-history") {
      const foreignSource = copy(lawful);
      foreignSource.items[0].new_target.pin.bound_dataset.source.source_id = "foreign-source";
      foreignSource.items[0].new_target.pin.bound_dataset.source.source_uid = id(93);
      invalid(await decode(spec.intent, envelope(foreignSource)));
    }
  }
});

test("fixture record-history filters at the exact requested checkpoint before paging; 100ns effective interval stays valid", async () => {
  const h = fixtureHarness();
  const identity = await offeredCatalog(h);
  const page = await fixtureRead(h, { operation: "catalog-history", ...identity, selector: first });
  let visible = page, reference: ObjectValue | undefined;
  for (let i = 0; i < 8; i++) {
    for (const event of visible.items) {
      for (const target of [event.prior_target, event.new_target]) if (target?.kind === "record") reference ??= target;
    }
    if (reference) break;
    expect(visible.next_cursor).not.toBeNull();
    visible = await fixtureRead(h, { operation: "catalog-history", ...identity,
      selector: { kind: "continue", cursor: visible.next_cursor } });
  }
  expect(reference).toBeDefined();
  const result = await fixtureRead(h, { operation: "record-history", record_uid: reference!.record_uid,
    selector: { kind: "first", limit: 1, selection: { kind: "checkpoint",
      store_generation: visible.stamp.store_generation, checkpoint: 10 } } });
  expect(result.items.map((v: ObjectValue) => [v.record_revision, v.change_seq])).toEqual([[1, 10]]);
  expect(result.next_cursor).toBeNull();
  const recordResult = await fixtureRead(h, { operation: "record", record_uid: reference!.record_uid,
    selector: { kind: "timeline", store_generation: visible.stamp.store_generation, checkpoint: 10,
      effective_at: "2026-12-01T00:00:00.0000001Z" } });
  expect(recordResult.record_revision).toBe(1);
  expect(recordResult.segment.effective_from).toBe("2026-12-01T00:00:00Z");
  const outside = h.client.read({ operation: "record", record_uid: reference!.record_uid,
    selector: { kind: "timeline", store_generation: visible.stamp.store_generation, checkpoint: 10,
      effective_at: "2026-12-02T00:00:00.0000000Z" } }, h.client.currentContext());
  await h.clock.advance(0);
  expect(await outside.result).toMatchObject({ kind: "service-error", status: 410 });
});

test("fixture declared recorded baseline 10 rejects 0/9, with lawful versions/catalog/record revisions at 10 and 25", async () => {
  // i5Fixtures declares every offered catalog/version/assignment/binding/I1 record
  // imported at 10, corrected at 25. These are recorded, not effective, instants.
  const h = fixtureHarness(), generation = "715a3b46-f4e2-44e1-a983-000000000001";
  await fixtureRead(h, { operation: "catalog-schema", schema_version: "1.0.0" });
  const catalog_id = "quartermaster-supply-chain", catalog_version = "0.1.0";
  const use_case_id = "supply-chain-impact", source_id = "fixture-evidence";
  const record_uid = "715a3b46-f4e2-44e1-a983-000000000064";
  for (const at of [0, 9, 10, 25]) {
    const selection = { kind: "checkpoint", store_generation: generation, checkpoint: at };
    const intents = [
      { operation: "catalog", catalog_id, catalog_version, selector: selection },
      { operation: "assignment", use_case_id, selector: selection },
      { operation: "binding", use_case_id, source_id, selector: selection },
      { operation: "versions", catalog_id, selector: { kind: "first", limit: 1, selection } },
      { operation: "catalog-history", catalog_id, catalog_version, selector: { kind: "first", limit: 1, selection } },
      { operation: "assignment-history", use_case_id, selector: { kind: "first", limit: 1, selection } },
      { operation: "binding-history", use_case_id, source_id, selector: { kind: "first", limit: 1, selection } },
      { operation: "record-history", record_uid, selector: { kind: "first", limit: 1, selection } },
      { operation: "record", record_uid, selector: { kind: "timeline", store_generation: generation,
        checkpoint: at, effective_at: "2026-12-01T00:00:00.0000001Z" } },
    ];
    let summary: ObjectValue | undefined, catalog: ObjectValue | undefined;
    for (const intent of intents) {
      const ticket = h.client.read(intent as Intent, h.client.currentContext()); await h.clock.advance(0);
      const result = await ticket.result;
      if (at < 10) {
        expect(result).toMatchObject({ kind: "service-error", status: 410,
          error: { detail: { kind: "history-availability", history_completeness: "unavailable",
            gaps: [{ code: "baseline-only", from_revision: null, to_revision: null }] } } });
        expect(result).not.toHaveProperty("value");
      } else {
        expect(result.kind).toBe("success");
        if (result.kind !== "success") throw new Error("Declared fixture baseline is not inspectable.");
        const value = result.value as ObjectValue;
        expect(value.stamp).toEqual({ store_generation: generation, recorded_checkpoint: at });
        if (intent.operation === "versions") { summary = value.items[0]; expect(summary!.revision).toBe(at === 10 ? 1 : 2); }
        if (intent.operation === "catalog") { catalog = value; expect(value.revision).toBe(at === 10 ? 1 : 2); }
        if (intent.operation === "record") expect(value.record_revision).toBe(at === 10 ? 1 : 2);
        if (intent.operation.endsWith("history")) {
          expect(value.items.length).toBeGreaterThan(0);
          for (const item of value.items) expect(item.change_seq).toBeLessThanOrEqual(at);
        }
      }
    }
    if (at >= 10) {
      expect(summary!.content_revision).toBe(catalog!.content_revision);
      expect(summary!.revision).toBe(catalog!.revision);
      expect(summary!.release).toEqual(catalog!.release);
    }
  }
});

for (const terminal of ["cancel", "deadline", "transport-failure"] as const) {
  test(`continuation chain invalidation on ${terminal}, without obsolete cleanup erasing a new chain`, async () => {
    const initial = copy(row("catalogs").value); initial.next_cursor = "private-old-chain";
    const renewed = copy(initial); renewed.next_cursor = "private-new-chain";
    const final = { ...copy(initial), next_cursor: null, items: [
      { catalog_id: "zz-next", name: "Fresh next page", actions: ["read"] },
    ] };
    let count = 0, rejectOld!: (reason: Error) => void;
    const h = harness(() => {
      count++;
      if (count === 2) return new Promise((_resolve, reject) => { rejectOld = reject; });
      return Promise.resolve(envelope(count === 1 ? initial : count === 3 ? renewed : final));
    });
    const context = h.client.currentContext();
    expect(await complete(h, h.client.read(row("catalogs").intent as Intent, context))).toMatchObject({ kind: "success" });
    const pending = h.client.read({ operation: "catalogs", selector: { kind: "continue", cursor: initial.next_cursor } }, context);
    await h.clock.turn();
    if (terminal === "cancel") h.client.cancel(pending);
    if (terminal === "deadline") { h.clock.time = 60000; await h.clock.turn(); }
    if (terminal === "transport-failure") rejectOld(new Error("PRIVATE-TRANSPORT-FAILURE"));
    expect(await pending.result).toMatchObject({ kind: "local-error",
      code: terminal === "cancel" ? "cancelled" : terminal === "deadline" ? "local-deadline" : "fixture-unavailable" });
    await assertContinuationLocallyRejected(h, context, initial.next_cursor);
    expect(h.calls).toHaveLength(2);
    expect(await complete(h, h.client.read(row("catalogs").intent as Intent, context))).toMatchObject({ kind: "success", value: renewed });
    rejectOld(new Error("OBSOLETE-REJECTION")); await h.clock.turn();
    expect(await complete(h, h.client.read({ operation: "catalogs", selector: { kind: "continue", cursor: renewed.next_cursor } }, context)))
      .toMatchObject({ kind: "success", value: final });
    expect(h.calls).toHaveLength(4);
  });
}
