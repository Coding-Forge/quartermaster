import { expect, test } from "@playwright/test";
import type { APIRequestContext, Locator, Page } from "@playwright/test";

const catalogId = "quartermaster-supply-chain";
const collection = `/catalogs/${catalogId}/versions`;
const useCaseId = "supply-chain-impact";
const toolPath = `/use-cases/${useCaseId}/tools`;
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
  const path = `/use-cases/${useCaseId}/assignment`;
  const current = await (await request.get(path, { headers: headers() })).json();
  const response = await request.put(path, {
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
  return { panel, tools: panel.getByRole("region", { name: "Local tool walkthrough", exact: true }) };
}

async function inspect(tools: Locator) {
  await tools.getByRole("button", { name: "Discover sources", exact: true }).click();
  await tools.getByLabel("Discovered source", { exact: true }).selectOption("quartermaster-gold");
  await tools.getByRole("button", { name: "Inspect semantic context", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Inspected semantic context", exact: true })).toBeVisible();
}

async function review(tools: Locator) {
  await inspect(tools);
  await tools.getByRole("button", { name: "Review dependency plan", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Reviewed dependency plan", exact: true })).toBeVisible();
}

test("requires explicit source selection and plan review, executes exact arguments and preserves scoped evidence", async ({ page, request }) => {
  await publish(request, "7.1.0");
  const revision = await pin(request, "7.1.0");
  const historyPath = `/use-cases/${useCaseId}/history`;
  const before = await (await request.get(historyPath, { headers: headers() })).json();
  const { panel, tools } = await open(page);
  const calls: { name: string; body: unknown }[] = [];
  page.on("request", event => {
    if (event.method() === "POST" && event.url().includes(`${toolPath}/`)) {
      calls.push({ name: event.url().split("/").at(-1)!, body: event.postDataJSON() });
    }
  });
  await tools.getByRole("button", { name: "Discover sources", exact: true }).click();
  await expect(tools.getByLabel("Discovered source", { exact: true })).toHaveValue("");
  await expect(tools.getByRole("button", { name: "Inspect semantic context", exact: true })).toBeDisabled();
  await tools.getByLabel("Discovered source", { exact: true }).selectOption("quartermaster-gold");
  await tools.getByRole("button", { name: "Inspect semantic context", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Inspected semantic context", exact: true })).toContainText("Supplier, Part, Program");
  await tools.getByLabel("Plan supplier ID", { exact: true }).fill("invalid-supplier");
  await tools.getByRole("button", { name: "Review dependency plan", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Reviewed dependency plan", exact: true })).toHaveCount(0);
  await tools.getByLabel("Plan supplier ID", { exact: true }).fill("DEMO-SUP-001");
  await tools.getByRole("button", { name: "Review dependency plan", exact: true }).click();
  const reviewed = tools.getByRole("region", { name: "Reviewed dependency plan", exact: true });
  await expect(reviewed).toContainText("7.1.0");
  expect(calls.map(call => call.name)).toEqual(["discover_sources", "get_semantic_context"]);
  await tools.getByRole("button", { name: "Execute reviewed plan", exact: true }).click();
  const result = tools.getByRole("region", { name: "Tool dependency result", exact: true });
  await expect(result).toContainText("DEMO-BOM-001");
  await expect(result).toContainText("2026-12-01");
  await expect(result).toContainText(`${catalogId} / 7.1.0`);
  await expect(result).not.toContainText("DEMO-PROG-002");
  expect(calls.at(-1)).toEqual({ name: "execute_query_plan", body: {
    operation: "supplier_dependencies", source_id: "quartermaster-gold", supplier_id: "DEMO-SUP-001",
    expected_assignment: { use_case_id: useCaseId, revision, catalog_id: catalogId, catalog_version: "7.1.0" },
  } });
  expect(await (await request.get(historyPath, { headers: headers() })).json()).toEqual(before);
  await tools.getByLabel("Plan supplier ID", { exact: true }).fill("DEMO-SUP-999");
  await expect(reviewed).toHaveCount(0);
  await expect(result).toHaveCount(0);
  await tools.getByRole("button", { name: "Review dependency plan", exact: true }).click();
  await tools.getByRole("button", { name: "Execute reviewed plan", exact: true }).click();
  await expect(result.getByRole("status", { name: "Tool execution result", exact: true })).toContainText("not proof of no global impact");
  await expect(result.getByRole("list", { name: "Synthetic evidence", exact: true }).getByRole("listitem")).toHaveCount(0);
  await tools.getByText("Source definitions and physical mappings", { exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await tools.getByLabel("Discovered source", { exact: true }).selectOption("");
  await expect(reviewed).toHaveCount(0);
  await expect(result).toHaveCount(0);
  await expect(tools.getByRole("region", { name: "Inspected semantic context", exact: true })).toHaveCount(0);
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(reviewed).toHaveCount(0);
  await expect(result).toHaveCount(0);
});

test("clears stale plans on reassignment or retirement and never selects a replacement automatically", async ({ page, request }) => {
  await publish(request, "7.2.0");
  await publish(request, "7.3.0");
  await pin(request, "7.2.0");
  const { panel, tools } = await open(page);
  await review(tools);
  const revision = await pin(request, "7.3.0");
  await tools.getByRole("button", { name: "Execute reviewed plan", exact: true }).click();
  await expect(tools.getByRole("alert")).toContainText("pin changed");
  await expect(tools.getByRole("region", { name: "Reviewed dependency plan", exact: true })).toHaveCount(0);
  await expect(tools.getByRole("region", { name: "Discovered sources", exact: true })).toHaveCount(0);
  await expect(panel.getByTestId("assignment-summary")).toContainText("7.3.0");
  await review(tools);
  expect((await request.post(`${collection}/7.3.0/retire`, {
    headers: headers("publisher"), data: { expected_revision: 1 },
  })).status()).toBe(204);
  await tools.getByRole("button", { name: "Execute reviewed plan", exact: true }).click();
  await expect(tools.getByRole("alert")).toContainText("no fallback or automatic retry");
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unavailable target: retired");
  await expect(tools.getByRole("button", { name: "Discover sources", exact: true })).toBeDisabled();
  expect((await request.post(`/use-cases/${useCaseId}/unassign`, {
    headers: headers("publisher"), data: { expected_revision: revision },
  })).status()).toBe(200);
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unassigned");
  await expect(tools.getByRole("button", { name: "Discover sources", exact: true })).toBeDisabled();
});

test("locks navigation and the other question while pending, clears failures and use-case or identity context", async ({ page, request }) => {
  await publish(request, "7.4.0");
  await pin(request, "7.4.0");
  const { panel, tools } = await open(page);
  await review(tools);
  await tools.getByRole("button", { name: "Execute reviewed plan", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Tool dependency result", exact: true })).toBeVisible();
  let release: (() => void) | undefined;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(`**${toolPath}/discover_sources`, async route => {
    await gate;
    await route.fulfill({
      status: 503, headers: { "X-Ontology-Mode": "local-test-identities" },
      contentType: "application/json", body: JSON.stringify({ detail: "Tool discovery unavailable." }),
    });
  });
  await tools.getByRole("button", { name: "Discover sources", exact: true }).click();
  await expect(panel.getByRole("button", { name: "Close assignments", exact: true })).toBeDisabled();
  await expect(panel.getByLabel("Use case", { exact: true })).toBeDisabled();
  await expect(panel.getByRole("button", { name: "Run synthetic question", exact: true })).toBeDisabled();
  await expect(tools.getByRole("region", { name: "Tool dependency result", exact: true })).toHaveCount(0);
  release!();
  await expect(tools.getByRole("alert")).toContainText("Tool discovery unavailable.");
  await expect(tools.getByRole("region", { name: "Inspected semantic context", exact: true })).toHaveCount(0);
  await page.unroute(`**${toolPath}/discover_sources`);
  await review(tools);
  await panel.getByLabel("Use case", { exact: true }).selectOption("procurement-planning");
  await expect(tools.getByRole("region", { name: "Reviewed dependency plan", exact: true })).toHaveCount(0);
  await expect(tools.getByRole("alert")).toHaveCount(0);
  await panel.getByLabel("Use case", { exact: true }).selectOption(useCaseId);
  await expect(tools.getByRole("region", { name: "Discovered sources", exact: true })).toHaveCount(0);
  await panel.getByRole("button", { name: "Close assignments", exact: true }).click();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-editor");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  await expect(tools.getByRole("region", { name: "Discovered sources", exact: true })).toHaveCount(0);
});

test("shows unsupported and empty discovery without enabling dependency execution", async ({ page, request }) => {
  await publish(request, "7.5.0", true);
  const revision = await pin(request, "7.5.0");
  const { tools } = await open(page);
  await inspect(tools);
  await expect(tools).toContainText("No supported fixture operations");
  await expect(tools.getByRole("button", { name: "Review dependency plan", exact: true })).toBeDisabled();
  await expect(tools.getByRole("button", { name: "Execute reviewed plan", exact: true })).toHaveCount(0);
  await page.route(`**${toolPath}/discover_sources`, route => route.fulfill({
    status: 200, headers: { "X-Ontology-Mode": "local-test-identities" }, contentType: "application/json",
    body: JSON.stringify({ assignment: { use_case_id: useCaseId, revision, catalog_id: catalogId, catalog_version: "7.5.0" }, sources: [] }),
  }));
  await tools.getByRole("button", { name: "Discover sources", exact: true }).click();
  await expect(tools).toContainText("No admitted sources in this pin");
  await expect(tools.getByRole("button", { name: "Inspect semantic context", exact: true })).toBeDisabled();
});
