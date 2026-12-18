import type { Page } from "@playwright/test";
import { test, expect, prefix, success, failure, capturedProgramRows } from "./wire.fixture";
import type { ManagedWire, Call } from "./wire.fixture";
import { SYNTHETIC_TOKEN } from "../pilot/msal.fixture";
import {
  uid, catalog, catalogId, version, head, config, capability, schemaReply,
  catalogReply, collection, dataset, source, sourceHash, programRecord,
  floatRecords, materialEvidence, findRow, recordFrom, requestStatus,
} from "./data.fixture";

// Actual managed main.tsx + ManagedClient + components, with test-only MSAL
// substitution and intercepted HTTP. No live connection, OBO, source admission,
// SQL isolation, authority recovery or deployed UI claim follows from this suite.
// Revision/time/UUID/receipt envelopes below are modeled transport metadata,
// never claims that the captured source had recorded historical mutations.
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const editor = (page: Page) => page.getByRole("region", { name: "Managed draft authoring", exact: true });
const recordPage = (page: Page) => page.getByRole("region", { name: "Record page", exact: true });
const inspector = (page: Page) => page.getByRole("region", { name: "Exact record revision", exact: true });
const uuidPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const writeId = (call: Call) => call.headers["idempotency-key"];

function planBootstrap(wire: ManagedWire) {
  wire.once("GET", "/capabilities", success(capability));
  wire.once("GET", "/catalog-schema", success(schemaReply));
}
async function signIn(page: Page, wire: ManagedWire) {
  wire.once("GET", "/web-config", success(config));
  planBootstrap(wire);
  await page.goto("/");
  await button(page, "Sign in").click();
  await expect(page.getByRole("heading", { name: "Authenticated managed ontology", exact: true })).toBeVisible();
}
async function selectCatalog(page: Page, wire: ManagedWire) {
  wire.once("GET", `/catalogs/${catalogId}/versions`, success(collection([{ catalog_version: version }])),
    [["limit", "50"]]);
  await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
  await expect(page.getByLabel("Version", { exact: true })).toBeEnabled();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("");
  wire.once("GET", head, success(catalogReply()));
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).toBeVisible();
}
async function selectDataset(page: Page) {
  await page.getByLabel("Source UID", { exact: true }).selectOption(source);
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue("");
  await page.getByLabel("Dataset", { exact: true }).selectOption(dataset);
  await expect(page.getByRole("region", { name: "Exact inspection context", exact: true })).toBeVisible();
}
async function browse(page: Page, wire: ManagedWire) {
  await signIn(page, wire);
  await selectCatalog(page, wire);
  await selectDataset(page);
}
function planRecords(wire: ManagedWire, items: unknown[], kind = "entity", cursor: string | null = null) {
  wire.once("GET", head + "/records", success(collection(items, cursor)), [
    ["dataset_id", dataset], ["kind", kind], ["limit", "50"],
  ]);
}
async function readRecords(page: Page, wire: ManagedWire, items: any[], kind = "entity", cursor: string | null = null) {
  await button(page, kind === "evidence" ? "Evidence" : "Records").click();
  if (kind === "relationship") await page.getByLabel("Kind", { exact: true }).selectOption("relationship");
  planRecords(wire, items, kind, cursor);
  await button(page, "Read bounded page").click();
  await expect(recordPage(page)).toContainText(`${items.length} items on this page.`);
}
async function inspectRecord(page: Page, wire: ManagedWire, record: any, index = 0) {
  wire.once("GET", `/records/${record.record_uid}`, success(record), [
    ["dataset_id", dataset], ["revision", String(record.revision)],
  ]);
  const definition = record.identity.definition_uid ?? record.identity.evidence_kind;
  await recordPage(page).getByRole("button", {
    name: `${record.identity.kind}: ${definition}`, exact: true,
  }).nth(index).click();
  await expect(inspector(page)).toBeVisible();
}
async function editDraft(page: Page) {
  await button(page, "Edit draft").click();
  await expect(editor(page)).toBeVisible();
  await page.getByLabel("Catalog name", { exact: true }).fill("Unconfirmed managed catalog description edit");
}
async function noStoredInputs(page: Page) {
  const state = await page.evaluate(async () => ({
    local: { ...localStorage }, session: { ...sessionStorage },
    databases: (await indexedDB.databases()).map(item => item.name),
  }));
  expect(JSON.stringify(state)).not.toContain(SYNTHETIC_TOKEN);
  expect(JSON.stringify(state)).not.toContain("Unconfirmed managed catalog description edit");
  expect(state.databases).toEqual([]);
}

test.afterEach(async ({ managedWire }, info) => {
  // Redacted route diagnostics only, never raw bearer headers or business bodies.
  if (info.status !== info.expectedStatus)
    console.log("Managed route diagnostics:", managedWire.calls.map(call =>
      `${call.method} ${call.path}?${new URLSearchParams(call.query)}`));
  for (const call of managedWire.calls) {
    if (call.path === "/web-config") expect(call.headers.authorization).toBeUndefined();
    else expect(call.headers.authorization).toBe(`Bearer ${SYNTHETIC_TOKEN}`);
    expect(JSON.stringify(call.query)).not.toContain(SYNTHETIC_TOKEN);
    expect(JSON.stringify(call.body)).not.toContain(SYNTHETIC_TOKEN);
  }
});

test("managed entry bootstraps serially and never auto-selects singleton context or calls pilot APIs", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  expect(managedWire.calls.map(call => call.path)).toEqual([
    "/web-config", "/capabilities", "/catalog-schema",
  ]);
  for (const label of ["Catalog", "Version", "Source UID", "Dataset"])
    await expect(page.getByLabel(label, { exact: true })).toHaveValue("");
  await selectCatalog(page, managedWire);
  await expect(page.getByLabel("Source UID", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue("");
  const count = managedWire.calls.length;
  await selectDataset(page);
  expect(managedWire.calls).toHaveLength(count);
  await expect(page.getByRole("navigation", { name: "Ontology sections" })).toContainText(
    "DefinitionsRecordsEvidenceHistory");
  await expect(page.getByRole("button", { name: /edit source|connect edge|delete edge|reconnect/i })).toHaveCount(0);
  await noStoredInputs(page);
});

test("browse uses current-admission context and only the returned actual program subset", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const context = page.getByRole("region", { name: "Exact inspection context", exact: true });
  await expect(context).toContainText("2026-12-01");
  await expect(context).toContainText("sequential-not-atomic");
  await context.getByText("Returned reconciliation", { exact: true }).click();
  await expect(context).toContainText("current-admission");
  await expect(context).toContainText("caller-visible");
  await expect(context).toContainText("withheld");
  const actual = capturedProgramRows("qm_gold_exposure_evidence", "DEMO-PROG-002");
  const returned = actual.map((row, index) => recordFrom(
    "qm_gold_exposure_evidence", row, ["BOMId"], uid(100 + index), "evidence", null, "exposure-evidence"));
  await readRecords(page, managedWire, returned, "evidence");
  await expect(recordPage(page)).toContainText("4 items on this page.");
  for (const hidden of capturedProgramRows("qm_gold_exposure_evidence", "DEMO-PROG-003"))
    await expect(recordPage(page)).not.toContainText(String(hidden.BOMId.value));
  const record = returned[0];
  await inspectRecord(page, managedWire, record);
  await expect(inspector(page)).toContainText("dbo.qm_gold_exposure_evidence");
  await expect(inspector(page)).toContainText('"t":"integer"');
  await expect(inspector(page)).toContainText('"t":"boolean"');
  await expect(inspector(page)).toContainText("not proof of atomicity or hosted OBO qualification");
  await expect(inspector(page)).not.toContainText("DEMO-PROG-003");
  await expect(inspector(page)).not.toContainText("DEMO-INV-ALLOC-005");
});

test("all four qualified captured float attributes display exact authoritative bits without numeric coercion", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const records = floatRecords();
  await readRecords(page, managedWire, records);
  const expectedBits = ["4052c00000000000", "4039000000000000", "404b800000000000", "4024000000000000"];
  for (let index = 0; index < records.length; index++) {
    await inspectRecord(page, managedWire, records[index], index);
    const properties = inspector(page).getByRole("region", { name: "Properties", exact: true });
    await expect(properties).toContainText(`{"t":"float64","bits":"${expectedBits[index]}"}`);
    await expect(inspector(page)).toContainText("dbo.qm_silver_supplier");
    await expect(inspector(page)).toContainText("fidelity_proof_sha256");
    await expect(properties).not.toContainText('"t":"decimal"');
  }
  expect(managedWire.writes()).toEqual([]);
});

test("nonfinite float structure is rejected before a record page can expose stale or approximate content", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const bad = floatRecords()[0];
  bad.payload.properties.RiskScore = { t: "float64", bits: "7ff0000000000000" };
  await button(page, "Records").click();
  planRecords(managedWire, [bad]);
  await button(page, "Read bounded page").click();
  await expect(page.getByRole("alert")).toContainText("Managed response unavailable or invalid");
  await expect(recordPage(page).getByRole("button")).toHaveCount(0);
  await expect(inspector(page)).toHaveCount(0);
});

test("actual evidence references select exact supporting revisions without expanding shared allocations", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const { evidence, allocation } = materialEvidence();
  await readRecords(page, managedWire, [evidence], "evidence");
  await inspectRecord(page, managedWire, evidence);
  managedWire.once("GET", `/records/${allocation.record_uid}`, success(allocation), [
    ["dataset_id", dataset], ["revision", "1"],
  ]);
  await inspector(page).getByRole("button", { name: /captured inventory allocation \/ segment 1/ }).click();
  await expect(inspector(page)).toContainText("DEMO-INV-ALLOC-004");
  await expect(inspector(page)).toContainText("DEMO-DEMAND-004");
  await expect(inspector(page)).not.toContainText("DEMO-INV-ALLOC-005");
  await expect(inspector(page)).not.toContainText("DEMO-DEMAND-005");
  expect(managedWire.calls.filter(call => call.path.startsWith("/records/")).map(call => call.query))
    .toEqual([
      [["dataset_id", dataset], ["revision", "1"]],
      [["dataset_id", dataset], ["revision", "1"]],
    ]);
});

test("denied evidence target clears old detail without searching another source or dataset", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const { evidence, allocation } = materialEvidence();
  await readRecords(page, managedWire, [evidence], "evidence");
  await inspectRecord(page, managedWire, evidence);
  managedWire.once("GET", `/records/${allocation.record_uid}`, failure("resource-unavailable", 404), [
    ["dataset_id", dataset], ["revision", "1"],
  ]);
  await inspector(page).getByRole("button", { name: /captured inventory allocation \/ segment 1/ }).click();
  await expect(page.getByRole("alert")).toContainText("resource-unavailable");
  await expect(inspector(page)).toHaveCount(0);
  expect(managedWire.calls.filter(call => call.path === `/records/${allocation.record_uid}`)).toHaveLength(1);
});

test("relationship endpoints resolve serially in the selected dataset and a denied endpoint discloses no partial detail", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const row = findRow("qm_silver_bom", "BOMId", "DEMO-BOM-008");
  const relationship = recordFrom("qm_silver_bom", row, ["BOMId"], uid(80), "relationship", uid(34));
  const program = programRecord("DEMO-PROG-002", uid(81));
  const part = recordFrom("qm_silver_part", findRow("qm_silver_part", "PartNumber", "DEMO-PART-007"),
    ["PartNumber"], uid(82), "entity", uid(35));
  relationship.endpoints = { source: program.record_uid, target: part.record_uid };
  await readRecords(page, managedWire, [relationship], "relationship");
  managedWire.once("GET", `/records/${relationship.record_uid}`, success(relationship), [
    ["dataset_id", dataset], ["revision", "1"],
  ]);
  managedWire.once("GET", `/records/${program.record_uid}`, success(program), [["dataset_id", dataset]]);
  managedWire.once("GET", `/records/${part.record_uid}`, failure("access-denied", 403), [["dataset_id", dataset]]);
  await recordPage(page).getByRole("button", { name: `relationship: ${uid(34)}`, exact: true }).click();
  await expect(page.getByRole("heading", { name: /Session or access changed/ })).toBeVisible();
  await expect(inspector(page)).toHaveCount(0);
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
  expect(managedWire.calls.filter(call => call.path.startsWith("/records/")).map(call => call.path))
    .toEqual([`/records/${relationship.record_uid}`, `/records/${program.record_uid}`, `/records/${part.record_uid}`]);
});

test("record history labels modeled baseline gaps and exact historical inspection never invents source event time", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const record = programRecord("DEMO-PROG-002");
  await readRecords(page, managedWire, [record]);
  await inspectRecord(page, managedWire, record);
  await button(page, "Inspect this record's history").click();
  managedWire.once("GET", `/records/${record.record_uid}/history`, success(collection([{
    revision: 1, recorded_at: "2026-12-18T18:00:00Z", content_hash: record.content_hash,
    action: "test-modeled-baseline", actor_ref: null,
  }])), [["dataset_id", dataset], ["limit", "50"]]);
  await button(page, "Read history").click();
  await expect(page.getByText("A baseline does not establish earlier history.", { exact: false })).toBeVisible();
  await expect(page.getByText(/test-modeled-baseline · Recorded\/import time:/)).toContainText("Source date: Unavailable");
  managedWire.once("GET", `/records/${record.record_uid}`, success(record), [
    ["dataset_id", dataset], ["revision", "1"],
  ]);
  await button(page, "Inspect revision 1").click();
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).toContainText("Historical inspection only");
  managedWire.once("GET", head, success(catalogReply()));
  await button(page, "Return to current explicitly").first().click();
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue("");
  await expect(inspector(page)).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).not.toContainText("Historical inspection only");
});

test("409 draft save retains inputs, protects mappings and requires confirmed discard instead of refreshed retry", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  const immutable = {
    entities: structuredClone(catalog.entity_types),
    relationships: structuredClone(catalog.relationship_types),
    sources: structuredClone(catalog.sources),
  };
  managedWire.once("PUT", head, call => failure("revision-conflict", 409, "not-applied", {
    code: "revision-conflict", outcome: "not-applied", request_uuid: writeId(call),
    expected_revision: 1, current_revision: 2,
    expected_source_manifest_hash: sourceHash, current_source_manifest_hash: sourceHash,
  }));
  await button(page, "Save full catalog").click();
  await expect(editor(page)).toContainText("All local inputs are retained");
  await expect(page.getByLabel("Catalog name", { exact: true })).toHaveValue("Unconfirmed managed catalog description edit");
  await expect(button(page, "Save full catalog")).toBeDisabled();
  const write = managedWire.writes()[0];
  expect(writeId(write)).toMatch(uuidPattern);
  expect(write.body.expected_revision).toBe(1);
  expect(write.body.expected_source_manifest_hash).toBe(sourceHash);
  expect(write.body.catalog.entity_types).toEqual(immutable.entities);
  expect(write.body.catalog.relationship_types).toEqual(immutable.relationships);
  expect(write.body.catalog.sources).toEqual(immutable.sources);
  expect(managedWire.writes()).toHaveLength(1);
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Discard inputs and reload exact version").click();
  await expect(editor(page)).toBeVisible();
  managedWire.once("GET", head, success(catalogReply(2)));
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Discard inputs and reload exact version").click();
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).toContainText("revision 2");
  expect(managedWire.writes()).toHaveLength(1);
});

test("one idempotency key binds an immutable intent; user retry retains it while changed content gets a new key", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  managedWire.once("PUT", head, failure("capacity-refused", 429, "not-applied"));
  await button(page, "Save full catalog").click();
  await expect(editor(page)).toContainText("capacity-refused");
  expect(managedWire.writes()).toHaveLength(1);
  const first = managedWire.writes()[0];
  managedWire.once("PUT", head, failure("capacity-refused", 429, "not-applied"));
  await button(page, "Save full catalog").click();
  await expect.poll(() => managedWire.writes().length).toBe(2);
  await expect(button(page, "Save full catalog")).toBeEnabled();
  expect(writeId(managedWire.writes()[1])).toBe(writeId(first));
  expect(managedWire.writes()[1].body).toEqual(first.body);
  await page.getByLabel("Catalog name", { exact: true }).fill("Changed immutable catalog metadata intent");
  managedWire.once("PUT", head, failure("capacity-refused", 429, "not-applied"));
  await button(page, "Save full catalog").click();
  await expect.poll(() => managedWire.writes().length).toBe(3);
  expect(writeId(managedWire.writes()[2])).toMatch(uuidPattern);
  expect(writeId(managedWire.writes()[2])).not.toBe(writeId(first));
});

test("successful save requires committed status and exact reload before announcing saved definitions", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  let saved: any;
  managedWire.once("PUT", head, call => {
    saved = catalogReply(2, call.body.catalog);
    return success(saved);
  });
  managedWire.once("GET", /^\/requests\/[0-9a-f-]{36}$/, call =>
    success(requestStatus(call.path.split("/").at(-1)!, "committed")));
  managedWire.once("GET", head, () => success(saved), [["revision", "2"]]);
  await button(page, "Save full catalog").click();
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByRole("status").filter({
    hasText: "Authoritatively saved and reloaded revision 2.",
  })).toHaveText("Authoritatively saved and reloaded revision 2. Records were not imported or repopulated.");
  expect(managedWire.calls.slice(-3).map(call => `${call.method} ${call.path}`)).toEqual([
    `PUT ${head}`, `GET /requests/${writeId(managedWire.writes()[0])}`, `GET ${head}`,
  ]);
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue("");
  await noStoredInputs(page);
});

test("confirmed save at revision N reloads exact N even when another editor has advanced the current head to N+1", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  const concurrentDocument = structuredClone(catalog);
  concurrentDocument.description = "Test-modeled concurrent editor metadata at revision 3";
  managedWire.currentHead(head, catalogReply(3, concurrentDocument));
  const before = managedWire.calls.length;
  let saved: any;
  managedWire.once("PUT", head, call => {
    saved = catalogReply(2, call.body.catalog);
    return success(saved);
  });
  managedWire.once("GET", /^\/requests\/[0-9a-f-]{36}$/, call =>
    success(requestStatus(call.path.split("/").at(-1)!, "committed")));
  managedWire.once("GET", head, () => success(saved), [["revision", "2"]]);
  await button(page, "Save full catalog").click();
  await expect(page.getByRole("status").filter({
    hasText: "Authoritatively saved and reloaded revision 2.",
  })).toHaveText("Authoritatively saved and reloaded revision 2. Records were not imported or repopulated.");
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Uncertain mutation", exact: true })).toHaveCount(0);
  const revision = page.getByRole("region", { name: "Catalog revision", exact: true });
  await expect(revision).toContainText("revision 2");
  await expect(revision).not.toContainText("revision 3");
  await expect(button(page, "Edit draft")).toBeEnabled();
  const reloads = managedWire.calls.slice(before).filter(call => call.method === "GET" && call.path === head);
  expect(reloads.map(call => call.query)).toEqual([[["revision", "2"]]]);
  expect(managedWire.writes()).toHaveLength(1);
});

test("scoped committed reconciliation reloads exact N instead of treating advanced head N+1 as an unknown write", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  const before = managedWire.calls.length;
  managedWire.once("PUT", head, failure("outcome-unknown", 503, "unknown"));
  await button(page, "Save full catalog").click();
  await expect(page.getByRole("region", { name: "Uncertain mutation", exact: true })).toBeVisible();
  const dispatched = managedWire.writes()[0];
  const confirmedDocument = structuredClone(dispatched.body.catalog);
  const currentDocument = structuredClone(confirmedDocument);
  currentDocument.description = "Test-modeled concurrent editor metadata at revision 3";
  managedWire.currentHead(head, catalogReply(3, currentDocument));
  const requestId = writeId(dispatched);
  managedWire.once("GET", `/requests/${requestId}`, success(requestStatus(requestId, "committed")));
  managedWire.once("GET", head, success(catalogReply(2, confirmedDocument)), [["revision", "2"]]);
  await button(page, "Check request status").click();
  await expect(page.getByRole("status").filter({
    hasText: "Committed status acknowledged; exact version reloaded.",
  })).toHaveText("Committed status acknowledged; exact version reloaded.");
  await expect(page.getByRole("region", { name: "Uncertain mutation", exact: true })).toHaveCount(0);
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).toContainText("revision 2");
  await expect(button(page, "Edit draft")).toBeEnabled();
  expect(managedWire.calls.slice(before).filter(call => call.method === "GET" && call.path === head)
    .map(call => call.query)).toEqual([[["revision", "2"]]]);
  expect(managedWire.writes()).toHaveLength(1);
  expect(writeId(managedWire.writes()[0])).toBe(requestId);
});

test("copy sends the exact source pin and metadata only and reloads the unused destination after acknowledgment", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await button(page, "Copy exact revision to unused version").click();
  await page.getByLabel("Unused destination version", { exact: true }).fill("0.2.0");
  await page.getByLabel("Change summary", { exact: true }).fill("Copy exact definitions for review");
  const document = structuredClone(catalog);
  document.catalog_version = "0.2.0";
  document.governance.change_summary = "Copy exact definitions for review";
  managedWire.once("POST", `/catalogs/${catalogId}/versions`, success(catalogReply(1, document), 201));
  managedWire.once("GET", /^\/requests\/[0-9a-f-]{36}$/, call => success(
    requestStatus(call.path.split("/").at(-1)!, "committed", "ontology.copy-catalog-version", 1, "0.2.0")));
  managedWire.once("GET", `/catalogs/${catalogId}/versions/0.2.0`, success(catalogReply(1, document)), [["revision", "1"]]);
  await button(page, "Copy exact revision").click();
  await expect(editor(page)).toHaveCount(0);
  const body = managedWire.writes()[0].body;
  expect(body).toEqual({
    source_catalog_id: catalogId, source_version: version, expected_source_revision: 1,
    expected_source_manifest_hash: sourceHash, catalog_version: "0.2.0",
    name: catalog.name, description: catalog.description, change_summary: "Copy exact definitions for review",
  });
  expect(body.catalog).toBeUndefined();
  expect(body.actor).toBeUndefined();
  expect(body.program_ids).toBeUndefined();
  await expect(page.getByRole("region", { name: "Catalog revision", exact: true })).toContainText("0.2.0 / revision 1");
});

test("unknown write freezes dirty inputs; unknown and not-found status reads cannot prove rollback or unlock writes", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  managedWire.once("PUT", head, failure("outcome-unknown", 503, "unknown"));
  await button(page, "Save full catalog").click();
  const fence = page.getByRole("region", { name: "Uncertain mutation", exact: true });
  await expect(fence).toBeVisible();
  const requestId = writeId(managedWire.writes()[0]);
  await expect(fence).toContainText(requestId);
  await expect(page.getByLabel("Catalog name", { exact: true })).toBeDisabled();
  await expect(button(page, "Save full catalog")).toBeDisabled();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  await expect(button(page, "Reload capabilities and clear selections")).toBeDisabled();
  managedWire.once("GET", `/requests/${requestId}`, success(requestStatus(requestId, "unknown")));
  await button(page, "Check request status").click();
  await expect(page.getByRole("status").filter({
    hasText: "Request status: unknown. Mutations remain frozen.",
  })).toHaveText("Request status: unknown. Mutations remain frozen.");
  managedWire.once("GET", `/requests/${requestId}`, failure("resource-unavailable", 404));
  await button(page, "Check request status").click();
  await expect(page.getByRole("alert").filter({ hasText: "resource-unavailable" })).toBeVisible();
  await expect(fence).toBeVisible();
  await expect(button(page, "Save full catalog")).toBeDisabled();
  expect(managedWire.writes()).toHaveLength(1);
  await noStoredInputs(page);
});

test("committed status whose exact-revision response violates its selector is rejected without resubmission", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  managedWire.once("PUT", head, { status: 503, abort: true });
  await button(page, "Save full catalog").click();
  await expect(page.getByRole("region", { name: "Uncertain mutation", exact: true })).toBeVisible();
  const requestId = writeId(managedWire.writes()[0]);
  managedWire.once("GET", `/requests/${requestId}`, success(requestStatus(requestId, "committed")));
  // This is a deliberately invalid response to revision=2, NOT a valid
  // advanced current head. Head advancement has separate positive regressions.
  managedWire.once("GET", head, success(catalogReply(3)), [["revision", "2"]]);
  await button(page, "Check request status").click();
  await expect(page.getByRole("alert").filter({ hasText: "Managed response unavailable or invalid" })).toBeVisible();
  await expect(button(page, "Save full catalog")).toBeDisabled();
  await expect(page.getByLabel("Catalog name", { exact: true })).toHaveValue("Unconfirmed managed catalog description edit");
  expect(managedWire.writes()).toHaveLength(1);
});

test("selection-stale continuation clears dependent context and requires explicit capability reload and reselection", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const record = programRecord("DEMO-PROG-002");
  await readRecords(page, managedWire, [record], "entity", "opaque-scope-checkpoint-cursor");
  managedWire.once("GET", head + "/records", failure("selection-stale", 409), [
    ["dataset_id", dataset], ["kind", "entity"], ["cursor", "opaque-scope-checkpoint-cursor"],
  ]);
  await recordPage(page).getByRole("button", { name: "Next page", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Selection is stale");
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Source UID", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue("");
  await expect(inspector(page)).toHaveCount(0);
  await expect(button(page, "Read bounded page")).toBeDisabled();
  expect(managedWire.calls.filter(call => call.path.endsWith("/records"))).toHaveLength(2);
  planBootstrap(managedWire);
  await button(page, "Reload capabilities and clear selections").click();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeEnabled();
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("");
});

test("catalog editor capability cannot override a current data-access denial", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  await expect(button(page, "Edit draft")).toBeEnabled();
  await button(page, "Records").click();
  managedWire.once("GET", head + "/records", failure("access-denied", 403), [
    ["dataset_id", dataset], ["kind", "entity"], ["limit", "50"],
  ]);
  await button(page, "Read bounded page").click();
  await expect(page.getByRole("heading", { name: /Session or access changed/ })).toBeVisible();
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
  await expect(inspector(page)).toHaveCount(0);
  await expect(editor(page)).toHaveCount(0);
  expect(managedWire.calls.filter(call => call.path.endsWith("/records"))).toHaveLength(1);
});

test("late old-session response cannot replace detail or context in a newly authenticated workspace", async ({ page, managedWire }) => {
  await browse(page, managedWire);
  const record = programRecord("DEMO-PROG-002");
  await readRecords(page, managedWire, [record]);
  const release = managedWire.hold("GET", `/records/${record.record_uid}`, success(record), [
    ["dataset_id", dataset], ["revision", "1"],
  ]);
  await recordPage(page).getByRole("button", { name: `entity: ${record.identity.definition_uid}`, exact: true }).click();
  await expect.poll(() => managedWire.calls.some(call => call.path === `/records/${record.record_uid}`)).toBe(true);
  await page.evaluate(() => window.dispatchEvent(new Event("pilot-test-account-change")));
  await expect(page.getByRole("heading", { name: /Session or access changed/ })).toBeVisible();
  // Keep the document and its held request alive. A reload would merely abort
  // the old response, while staying signed out would hide even corrupted detail.
  planBootstrap(managedWire);
  await button(page, "Sign in").click();
  await expect(page.getByRole("heading", { name: "Authenticated managed ontology", exact: true })).toBeVisible();
  await selectCatalog(page, managedWire);
  await selectDataset(page);
  const replacement = programRecord("DEMO-PROG-003", uid(41));
  await readRecords(page, managedWire, [replacement]);
  await inspectRecord(page, managedWire, replacement);
  await expect(inspector(page)).toContainText(replacement.record_uid);
  await expect(inspector(page).getByRole("region", { name: "Properties", exact: true }))
    .toContainText("DEMO-PROG-003");
  const context = page.getByRole("region", { name: "Exact inspection context", exact: true });
  const newContext = await context.innerText();
  release();
  await release.delivered;
  await page.waitForFunction(recordId => {
    const audit = window as typeof window & {
      __managedRecordCompletions?: { recordId: string; outcome: string }[];
    };
    return audit.__managedRecordCompletions?.some(item =>
      item.recordId === recordId && item.outcome === "fulfilled") === true;
  }, record.record_uid);
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveValue(catalogId);
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue(version);
  await expect(page.getByLabel("Source UID", { exact: true })).toHaveValue(source);
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue(dataset);
  expect(await context.innerText()).toBe(newContext);
  await expect(inspector(page)).toContainText(replacement.record_uid);
  await expect(inspector(page)).not.toContainText(record.record_uid);
  await expect(inspector(page).getByRole("region", { name: "Properties", exact: true }))
    .toContainText("DEMO-PROG-003");
  await expect(inspector(page)).not.toContainText("DEMO-PROG-002");
  await noStoredInputs(page);
});

test("session change during dirty editing clears the complete draft and offers no queued write", async ({ page, managedWire }) => {
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await editDraft(page);
  await page.evaluate(() => window.dispatchEvent(new Event("pilot-test-account-change")));
  await expect(page.getByRole("heading", { name: /Session or access changed/ })).toBeVisible();
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByLabel("Catalog name", { exact: true })).toHaveCount(0);
  expect(managedWire.writes()).toEqual([]);
  await noStoredInputs(page);
});

test("narrow keyboard authoring preserves focus, dirty cancellation and unfinished-addition guards without page overflow", async ({ page, managedWire }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page, managedWire);
  await selectCatalog(page, managedWire);
  await button(page, "Edit draft").focus();
  await page.keyboard.press("Enter");
  await expect(editor(page).getByRole("heading", { name: "Edit draft definitions", exact: true })).toBeFocused();
  const name = page.getByLabel("Catalog name", { exact: true });
  await name.focus();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.type("Unconfirmed managed catalog description edit");
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  await button(page, "New entity type").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("group", { name: "Unstaged addition", exact: true })).toBeVisible();
  await expect(button(page, "Save full catalog")).toBeDisabled();
  expect(await page.evaluate(() => {
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  })).toBe(true);
  // Explicit session-clear confirmation is available even while an unfinished
  // addition is dirty; dismissing it must retain the editor and its inputs.
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Sign out and clear workspace").focus();
  await page.keyboard.press("Enter");
  await expect(editor(page)).toBeVisible();
  await expect(name).toHaveValue("Unconfirmed managed catalog description edit");
  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
  expect(overflow).toBe(false);
  expect(managedWire.writes()).toEqual([]);
});

test("wrong managed contract fails at entry without authentication, alternate backend or retained content", async ({ page, managedWire }) => {
  managedWire.once("GET", "/web-config", { ...success(config), corrupt: "contract" });
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("No alternate backend was selected");
  await expect(button(page, "Sign in")).toHaveCount(0);
  expect(managedWire.calls.map(call => call.path)).toEqual(["/web-config"]);
  expect(await page.evaluate(() => (window as any).__msalCalls ?? [])).toEqual([]);
});
