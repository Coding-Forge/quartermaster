import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

// The only business row is the curated actual capture, never a generated replacement.
const capture = JSON.parse(readFileSync(new URL("../../../../ontology/contracts/fixtures/source-derived-observation.json", import.meta.url), "utf8"));
const row = Object.fromEntries(Object.entries(capture.raw_rows[0]).map(([key, cell]) => [key, cell.value]));
const object = capture.metadata.objects[0];
const requestId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

function answer({ empty = false } = {}) {
  const status = empty ? "no_matching_authorized_evidence" : "answered";
  return {
    request_id: requestId, status,
    answer: empty
      ? "No matching authorized dependency evidence was returned. This does not establish no impact."
      : `Recorded dependency: ${row.SupplierId}, ${row.ProgramId}, ${row.PartNumber}, ${row.BOMId}; BOM quantity ${row.BOMQuantity}.`,
    routing: { workflow: "source_catalog", source_scope: "Mock admitted source configuration" },
    tool_result: {
      format: "source-dependency-answer-v1", status, supplier_id: row.SupplierId,
      authorized_program_scope: [row.ProgramId],
      programs: empty ? [] : [{ program_id: row.ProgramId, part_ids: [row.PartNumber] }],
      facts: empty ? [] : [{
        supplier_id: row.SupplierId, program_id: row.ProgramId, part_number: row.PartNumber,
        bom_id: row.BOMId, bom_quantity: row.BOMQuantity, sole_source: row.SoleSource,
      }],
      schedule_impact_calculated: row.ScheduleImpactCalculated,
      // These pin/registry/catalog values are explicitly MOCK trust/config metadata,
      // not source observations, deployed state or published approval.
      provenance: {
        pin: {
          artifact_id: "mock-source-artifact", artifact_version: "1.0.0",
          artifact_sha256: "a".repeat(64), source_registry_id: "mock-source-registry",
          source_registry_revision: 1, admission_revision: 1,
        },
        catalog_id: "mock-source-catalog", catalog_version: "1.0.0",
        catalog_status: "draft", origin: "source-derived", source_id: "mock-source",
        object_schema: object.schema_name, object_name: object.object_name,
        snapshot: row.AsOfDate, dataset_version: row.DatasetVersion,
        calculation_version: row.CalculationVersion,
        metadata_capture_sha256: capture.captures.metadata.sha256,
        source_inspection_capture_sha256: capture.captures.inspection.sha256,
      },
      limitations: ["Captured dependency evidence only; no schedule impact calculated."],
    },
  };
}

async function prepare(page) {
  // Existing hosted Playwright fixture server + auth-adapter route pattern.
  await page.route("**/web-config", (route) => route.fulfill({ json: {
    enabled: true, tenant_id: "11111111-1111-4111-8111-111111111111",
    client_id: "33333333-3333-4333-8333-333333333333",
    api_scope: "api://22222222-2222-4222-8222-222222222222/access_as_user",
    question_routing: true, source_catalog: true,
  } }));
  await page.route("**/assets/auth.js", (route) => route.fulfill({
    contentType: "text/javascript",
    body: `export async function createAuth() { return {
      async signIn() {}, async token() { return "synthetic-browser-test-token"; },
      async clear() {}
    }; }`,
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeEnabled();
}

async function ask(page) {
  await page.getByLabel("Your question").fill(`Show recorded dependencies for ${row.SupplierId}.`);
  await page.getByRole("button", { name: "Ask question" }).click();
}

test("source catalog renders actual checked facts and source-derived draft provenance, not material analysis", async ({ page }) => {
  const calls = [];
  await page.route("**/questions", (route) => {
    calls.push(route.request());
    return route.fulfill({ json: answer() });
  });
  await prepare(page);
  await ask(page);
  await expect(page.locator("#result")).toBeVisible();
  for (const value of [row.SupplierId, row.ProgramId, row.PartNumber, row.BOMId]) {
    await expect(page.locator("#answer-facts")).toContainText(value);
  }
  await expect(page.locator("#answer-facts")).toContainText(`BOM quantity ${row.BOMQuantity}`);
  await expect(page.locator("#answer-facts")).toContainText("sole-source: yes");
  await expect(page.locator("#answer-context")).toContainText("SOURCE-DERIVED DRAFT");
  await expect(page.locator("#answer-context")).toContainText("Operator admission is not published approval");
  for (const value of [object.object_name, row.AsOfDate, row.DatasetVersion, row.CalculationVersion,
    capture.captures.metadata.sha256, capture.captures.inspection.sha256]) {
    await expect(page.locator("#answer-context")).toContainText(value);
  }
  await expect(page.locator("#answer-limitations")).toContainText("No supplier delay days");
  await expect(page.locator("#material-readiness")).toBeHidden();
  expect(calls).toHaveLength(1);
  expect(calls[0].headers().authorization).toBe("Bearer synthetic-browser-test-token");
  expect(calls[0].postDataJSON().question).toContain(row.SupplierId);
  await page.getByRole("button", { name: "Clear session" }).click();
  await expect(page.locator("#result")).toBeHidden();
  await expect(page.locator("#answer-context")).toHaveText("");
  await expect(page.locator("#answer-facts")).toBeEmpty();
});

test("no matching authorized evidence retains provenance but clears prior checked facts", async ({ page }) => {
  let count = 0;
  await page.route("**/questions", (route) => route.fulfill({ json: answer({ empty: ++count > 1 }) }));
  await prepare(page);
  await ask(page);
  await expect(page.locator("#answer-facts")).toContainText(row.BOMId);
  await ask(page);
  await expect(page.locator("#answer")).toContainText("No matching authorized");
  await expect(page.locator("#answer-facts")).toBeEmpty();
  await expect(page.locator("#answer-context")).toContainText(object.object_name);
  await expect(page.locator("#answer-limitations")).toContainText("not proof");
  expect(count).toBe(2);
});

test("stale pin error clears old evidence without retry and an independent success clears the error", async ({ page }) => {
  let count = 0;
  await page.route("**/questions", (route) => {
    count++;
    return count === 2
      ? route.fulfill({ status: 409, json: { detail: { code: "source_catalog_stale", request_id: requestId } } })
      : route.fulfill({ json: answer() });
  });
  await prepare(page);
  await ask(page);
  await expect(page.locator("#answer-facts")).toContainText(row.BOMId);
  await ask(page);
  await expect(page.getByRole("alert")).toContainText("stale");
  await expect(page.getByRole("alert")).toContainText(`Request ID: ${requestId}`);
  await expect(page.locator("#result")).toBeHidden();
  await expect(page.locator("#answer-context")).toHaveText("");
  await expect(page.locator("#answer-facts")).toBeEmpty();
  expect(count).toBe(2);
  await ask(page);
  await expect(page.locator("#result")).toBeVisible();
  await expect(page.getByRole("alert")).toBeHidden();
  expect(count).toBe(3);
});

test("missing pins, facts, and cross-layer type or coverage corruption never become visible evidence", async ({ page }) => {
  // Collaborator response corruption only. No replacement business facts.
  const corruptions = [
    (result) => { delete result.tool_result.provenance.pin; },
    (result) => { delete result.tool_result.facts[0].bom_quantity; },
    (result) => { result.tool_result.provenance.pin.artifact_version = 1; },
    (result) => { result.tool_result.provenance.pin.admission_revision = true; },
    (result) => { result.tool_result.provenance.pin.source_registry_revision = Number.MAX_SAFE_INTEGER + 1; },
    (result) => { result.tool_result.programs = []; },
    (result) => { result.tool_result.facts.push(structuredClone(result.tool_result.facts[0])); },
    (result) => { result.tool_result.limitations = Array(21).fill(result.tool_result.limitations[0]); },
    (result) => { result.tool_result.limitations = []; },
    (result) => { result.tool_result.provenance.pin.artifact_version = "1"; },
    (result) => { result.routing.workflow = "supply_chain"; },
    (result) => { result.tool_result.provenance.extra = "mock extra metadata"; },
  ];
  let mutation = null;
  let count = 0;
  await page.route("**/questions", (route) => {
    count++;
    const result = answer();
    mutation?.(result);
    return route.fulfill({ json: result });
  });
  await prepare(page);
  for (const corrupt of corruptions) {
    mutation = null;
    await ask(page);
    await expect(page.locator("#answer-facts")).toContainText(row.BOMId);
    mutation = corrupt;
    await ask(page);
    await expect(page.getByRole("alert")).toContainText("unexpected");
    await expect(page.locator("#result")).toBeHidden();
    await expect(page.locator("#answer-facts")).toBeEmpty();
    await expect(page.locator("#answer-context")).toHaveText("");
  }
  expect(count).toBe(corruptions.length * 2);
});

test("source clarification and unsupported guidance clear checked evidence without pretending to be answers", async ({ page }) => {
  const calls = [];
  let outcome = "answered";
  await page.route("**/questions", (route) => {
    calls.push(route.request().postDataJSON());
    const result = answer();
    if (outcome !== "answered") {
      result.status = outcome;
      result.answer = outcome === "clarification"
        ? "Please specify the supplier ID and intended source for the dependency question."
        : "This source workflow supports recorded supplier dependencies only.";
      result.tool_result = null;
    }
    return route.fulfill({ json: result });
  });
  await prepare(page);
  await ask(page);
  await expect(page.locator("#answer-facts")).toContainText(row.BOMId);
  outcome = "clarification";
  await ask(page);
  await expect(page.locator("#clarification")).toBeVisible();
  await expect(page.locator("#clarification-answer")).toContainText("supplier ID");
  await expect(page.locator("#result")).toBeHidden();
  await expect(page.locator("#answer-facts")).toBeEmpty();
  await expect(page.getByRole("alert")).toBeHidden();
  outcome = "unsupported";
  await ask(page);
  expect(calls[2].clarification_context).toHaveLength(2);
  await expect(page.locator("#clarification-answer")).toContainText("recorded supplier dependencies only");
  await expect(page.locator("#result")).toBeHidden();
  await expect(page.getByRole("alert")).toBeHidden();
  outcome = "answered";
  await ask(page);
  expect(calls[3].clarification_context).toEqual([]);
  await expect(page.locator("#result")).toBeVisible();
  await expect(page.locator("#clarification")).toBeHidden();
  expect(calls).toHaveLength(4);
});
