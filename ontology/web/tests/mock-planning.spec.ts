import { expect, test } from "@playwright/test";
import type { APIRequestContext, Locator, Page } from "@playwright/test";

const catalogId = "quartermaster-supply-chain";
const collection = `/catalogs/${catalogId}/versions`;
const useCaseId = "supply-chain-impact";
const path = `/use-cases/${useCaseId}`;
const headers = (role = "editor") => ({ "X-Demo-Actor": `demo-${role}` });

async function publish(request: APIRequestContext, version: string, unsupported = false) {
  const { catalog } = await (await request.get(`${collection}/0.1.0`, { headers: headers() })).json();
  catalog.catalog_version = version;
  if (unsupported) catalog.relationship_types = catalog.relationship_types.filter((item: { id: string }) => item.id !== "requires");
  expect((await request.post(collection, { headers: headers(), data: { catalog } })).status()).toBe(201);
  for (const [action, role] of [["validate", "editor"], ["review", "reviewer"], ["publish", "publisher"]]) {
    expect((await request.post(`${collection}/${version}/${action}`, {
      headers: headers(role), data: { expected_revision: 1 },
    })).status()).toBe(204);
  }
}

async function pin(request: APIRequestContext, version: string) {
  const current = await (await request.get(`${path}/assignment`, { headers: headers() })).json();
  const response = await request.put(`${path}/assignment`, {
    headers: headers("publisher"),
    data: { expected_revision: current.revision, catalog_id: catalogId, catalog_version: version },
  });
  expect(response.status()).toBe(200);
  return (await response.json()).revision as number;
}

async function open(page: Page) {
  await page.goto("/");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  const panel = page.getByRole("region", { name: "Use-case assignments", exact: true });
  await panel.getByLabel("Use case", { exact: true }).selectOption(useCaseId);
  await expect(panel.getByTestId("assignment-summary")).toContainText("Published target");
  return { panel, mock: panel.getByRole("region", { name: "Mock question planning", exact: true }) };
}

async function plan(mock: Locator) {
  await mock.getByRole("button", { name: "Plan mock question", exact: true }).click();
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toBeVisible();
}

async function review(mock: Locator) {
  await plan(mock);
  await mock.getByRole("button", { name: "Review mock plan", exact: true }).click();
  await expect(mock.getByRole("status", { name: "Mock plan review", exact: true })).toContainText("No evidence was executed");
}

test("hides the mock flow when configuration is disabled and preserves existing flows", async ({ page, request }) => {
  await publish(request, "8.0.0");
  await pin(request, "8.0.0");
  await page.route("**/mock-planning", async route => {
    if (route.request().method() !== "GET") return route.continue();
    await route.fulfill({
      status: 200, headers: { "X-Ontology-Mode": "local-test-identities" },
      contentType: "application/json",
      body: JSON.stringify({ enabled: false, mode: "deterministic-mock-planning" }),
    });
  });
  const { panel, mock } = await open(page);
  await expect(mock).toHaveCount(0);
  await expect(panel.getByRole("button", { name: "Run synthetic question", exact: true })).toBeEnabled();
  await expect(panel.getByRole("button", { name: "Discover sources", exact: true })).toBeEnabled();
});

test("plans without evidence, requires explicit review and executes exact governed arguments", async ({ page, request }) => {
  await publish(request, "8.1.0");
  const revision = await pin(request, "8.1.0");
  const before = await (await request.get(`${path}/history`, { headers: headers() })).json();
  const { mock } = await open(page);
  const calls: { name: string; body: unknown }[] = [];
  page.on("request", event => {
    if (event.method() === "POST" && event.url().includes(`${path}/`)) {
      calls.push({ name: event.url().split("/").at(-1)!, body: event.postDataJSON() });
    }
  });
  await plan(mock);
  const proposed = mock.getByRole("region", { name: "Proposed mock plan", exact: true });
  await expect(proposed).toContainText("8.1.0");
  await expect(mock).toContainText("2 mock planner calls / 2 metadata reads");
  await expect(mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true })).toBeDisabled();
  expect(calls).toEqual([{ name: "mock-planning", body: { question: "Which programs depend on DEMO-SUP-001?" } }]);
  const result = mock.getByRole("region", { name: "Mock dependency result", exact: true });
  await expect(result).toHaveCount(0);
  await mock.getByRole("button", { name: "Review mock plan", exact: true }).click();
  expect(calls).toHaveLength(1);
  await mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true }).click();
  await expect(result).toContainText("DEMO-BOM-001");
  await expect(result).toContainText("2026-12-01");
  await expect(result).toContainText(`${catalogId} / 8.1.0`);
  await expect(result).not.toContainText("DEMO-PROG-002");
  expect(calls.at(-1)).toEqual({ name: "execute_query_plan", body: {
    operation: "supplier_dependencies", source_id: "quartermaster-gold", supplier_id: "DEMO-SUP-001",
    expected_assignment: { use_case_id: useCaseId, revision, catalog_id: catalogId, catalog_version: "8.1.0" },
  } });
  expect(await (await request.get(`${path}/history`, { headers: headers() })).json()).toEqual(before);
  await mock.getByLabel("Mock planning question", { exact: true }).fill("Which programs depend on DEMO-SUP-999?");
  await expect(proposed).toHaveCount(0);
  await expect(result).toHaveCount(0);
  await expect(mock.getByRole("status", { name: "Mock plan review", exact: true })).toHaveCount(0);
  await review(mock);
  await mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true }).click();
  await expect(result.getByRole("status", { name: "Mock execution result", exact: true })).toContainText("not proof of no global impact");
  await expect(result.getByRole("list", { name: "Synthetic evidence", exact: true }).getByRole("listitem")).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("clarifies unsupported question shapes and displays unsupported metadata without an executable plan", async ({ page, request }) => {
  await publish(request, "8.2.0");
  await pin(request, "8.2.0");
  const { panel, mock } = await open(page);
  for (const question of [
    "Which programs depend on Acme?", "Which programs depend on DEMO-SUP-001 and DEMO-SUP-002?",
    "Which programs depend on DEMO-SUP-001? Only sole-source parts.",
    "Which programs depend on DEMO-SUP-001 as of 2027-01-01?", "Forecast schedules for DEMO-SUP-001",
  ]) {
    await mock.getByLabel("Mock planning question", { exact: true }).fill(question);
    await mock.getByRole("button", { name: "Plan mock question", exact: true }).click();
    await expect(mock.getByRole("status", { name: "Mock planning outcome", exact: true })).toContainText("clarification");
    await expect(mock).toContainText("0 mock planner calls / 1 metadata reads");
    await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
    await expect(mock.getByRole("region", { name: "Mock dependency result", exact: true })).toHaveCount(0);
  }
  await publish(request, "8.2.1", true);
  await pin(request, "8.2.1");
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await mock.getByRole("button", { name: "Plan mock question", exact: true }).click();
  await expect(mock.getByRole("status", { name: "Mock planning outcome", exact: true })).toContainText("unsupported");
  await expect(mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true })).toHaveCount(0);
});

test("clears stale plans on reassignment, retirement and unassignment without selecting a replacement", async ({ page, request }) => {
  await publish(request, "8.3.0");
  await publish(request, "8.4.0");
  await pin(request, "8.3.0");
  const { panel, mock } = await open(page);
  await review(mock);
  const revision = await pin(request, "8.4.0");
  await mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true }).click();
  await expect(mock.getByRole("alert")).toContainText("pin changed");
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await expect(mock.getByRole("status", { name: "Mock plan review", exact: true })).toHaveCount(0);
  await expect(panel.getByTestId("assignment-summary")).toContainText("8.4.0");
  await review(mock);
  expect((await request.post(`${collection}/8.4.0/retire`, {
    headers: headers("publisher"), data: { expected_revision: 1 },
  })).status()).toBe(204);
  await mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true }).click();
  await expect(mock.getByRole("alert")).toContainText("no fallback or automatic retry");
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unavailable target: retired");
  await expect(mock.getByRole("button", { name: "Plan mock question", exact: true })).toBeDisabled();
  expect((await request.post(`${path}/unassign`, {
    headers: headers("publisher"), data: { expected_revision: revision },
  })).status()).toBe(200);
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unassigned");
  await expect(mock.getByRole("button", { name: "Plan mock question", exact: true })).toBeDisabled();
});

test("locks all flows while pending and clears failures, reloads, use-case and identity changes", async ({ page, request }) => {
  await publish(request, "8.5.0");
  await pin(request, "8.5.0");
  const { panel, mock } = await open(page);
  await review(mock);
  await mock.getByRole("button", { name: "Execute reviewed mock plan", exact: true }).click();
  await expect(mock.getByRole("region", { name: "Mock dependency result", exact: true })).toBeVisible();
  let release: (() => void) | undefined;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(`**${path}/mock-planning`, async route => {
    await gate;
    await route.fulfill({
      status: 503, headers: { "X-Ontology-Mode": "local-test-identities" },
      contentType: "application/json", body: JSON.stringify({ detail: "Mock planning unavailable." }),
    });
  });
  await mock.getByRole("button", { name: "Plan mock question", exact: true }).click();
  await expect(panel.getByRole("button", { name: "Close assignments", exact: true })).toBeDisabled();
  await expect(panel.getByLabel("Use case", { exact: true })).toBeDisabled();
  await expect(page.getByLabel("Test identity", { exact: true })).toBeDisabled();
  await expect(panel.getByRole("button", { name: "Run synthetic question", exact: true })).toBeDisabled();
  await expect(panel.getByRole("button", { name: "Discover sources", exact: true })).toBeDisabled();
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await expect(mock.getByRole("region", { name: "Mock dependency result", exact: true })).toHaveCount(0);
  release!();
  await expect(mock.getByRole("alert")).toContainText("Previous plans and answers were cleared");
  await page.unroute(`**${path}/mock-planning`);
  await review(mock);
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await review(mock);
  await panel.getByLabel("Use case", { exact: true }).selectOption("procurement-planning");
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await expect(mock.getByRole("alert")).toHaveCount(0);
  await panel.getByLabel("Use case", { exact: true }).selectOption(useCaseId);
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await review(mock);
  await panel.getByRole("button", { name: "Close assignments", exact: true }).click();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-publisher");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  await panel.getByLabel("Use case", { exact: true }).selectOption(useCaseId);
  await expect(mock.getByRole("region", { name: "Proposed mock plan", exact: true })).toHaveCount(0);
  await review(mock);
  await panel.getByRole("button", { name: "Change assignment", exact: true }).click();
  await expect(mock).toHaveCount(0);
});
