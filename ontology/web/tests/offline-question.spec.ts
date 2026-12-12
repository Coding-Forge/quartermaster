import { expect, test } from "@playwright/test";
import type { APIRequestContext, Page } from "@playwright/test";

const catalogId = "quartermaster-supply-chain";
const collection = `/catalogs/${catalogId}/versions`;
const useCaseId = "supply-chain-impact";
const headers = (role = "editor") => ({ "X-Demo-Actor": `demo-${role}` });
const questionPath = `/use-cases/${useCaseId}/offline-dependencies`;

async function publish(request: APIRequestContext, version: string) {
  const { catalog } = await (await request.get(`${collection}/0.1.0`, { headers: headers() })).json();
  catalog.catalog_version = version;
  expect((await request.post(collection, { headers: headers(), data: { catalog } })).status()).toBe(201);
  for (const [action, role] of [["validate", "editor"], ["review", "reviewer"], ["publish", "publisher"]]) {
    expect((await request.post(`${collection}/${version}/${action}`, {
      headers: headers(role), data: { expected_revision: 1 },
    })).status()).toBe(204);
  }
}

async function pin(request: APIRequestContext, version: string, id = useCaseId) {
  const path = `/use-cases/${id}/assignment`;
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
  return panel;
}

test("answers with exact pin and authorized evidence, retains empty-result caveats, and follows explicit reassignment", async ({ page, request }) => {
  await publish(request, "6.1.0");
  await publish(request, "6.2.0");
  const revision = await pin(request, "6.1.0");
  const historyPath = `/use-cases/${useCaseId}/history`;
  const before = await (await request.get(historyPath, { headers: headers() })).json();
  const panel = await open(page);
  const result = panel.getByRole("region", { name: "Synthetic dependency result", exact: true });
  const writes: unknown[] = [];
  page.on("request", event => {
    if (event.method() === "POST" && event.url().endsWith("/offline-dependencies")) writes.push(event.postDataJSON());
  });
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toBeVisible();
  await expect(result.getByRole("status", { name: "Synthetic question result" })).toContainText("DEMO-PROG-001");
  await expect(result).toContainText(`${catalogId} / 6.1.0`);
  await expect(result).toContainText("2026-12-01");
  await expect(result).toContainText("DEMO-BOM-001");
  await expect(result).not.toContainText("DEMO-PROG-002");
  await expect(result.locator("dt", { hasText: "Assignment revision" }).locator("+ dd")).toHaveText(String(revision));
  expect(writes).toEqual([{ supplier_id: "DEMO-SUP-001" }]);
  expect(await (await request.get(historyPath, { headers: headers() })).json()).toEqual(before);
  await panel.getByRole("button", { name: "Check pinned release", exact: true }).click();
  await expect(result).toHaveCount(0);
  await expect(panel.getByRole("status", { name: "Assignment result" })).toContainText("Resolved");
  await panel.getByLabel("Synthetic supplier ID", { exact: true }).fill("DEMO-SUP-999");
  await expect(result).toHaveCount(0);
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result.getByRole("status", { name: "Synthetic question result" })).toContainText("not proof of no global impact");
  await expect(result.getByRole("list", { name: "Synthetic evidence" }).getByRole("listitem")).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await pin(request, "6.2.0");
  await panel.getByLabel("Synthetic supplier ID", { exact: true }).fill("DEMO-SUP-001");
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toContainText(`${catalogId} / 6.2.0`);
  await expect(panel.getByTestId("assignment-summary")).toContainText("6.2.0");
});

test("rejects a retired pin before answering and disables the question after retirement or unassignment", async ({ page, request }) => {
  await publish(request, "6.3.0");
  await publish(request, "6.4.0");
  const revision = await pin(request, "6.3.0");
  const panel = await open(page);
  const result = panel.getByRole("region", { name: "Synthetic dependency result", exact: true });
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toBeVisible();
  expect((await request.post(`${collection}/6.3.0/retire`, {
    headers: headers("publisher"), data: { expected_revision: 1 },
  })).status()).toBe(204);
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(panel.getByRole("alert")).toContainText("no fallback or automatic retry");
  await expect(result).toHaveCount(0);
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unavailable target: retired");
  await expect(panel.getByRole("button", { name: "Run synthetic question", exact: true })).toBeDisabled();
  expect((await request.post(`/use-cases/${useCaseId}/unassign`, {
    headers: headers("publisher"), data: { expected_revision: revision },
  })).status()).toBe(200);
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unassigned");
  await expect(panel.getByRole("button", { name: "Run synthetic question", exact: true })).toBeDisabled();
});

test("clears previous answers during requests, on failures, and across use-case and identity changes", async ({ page, request }) => {
  await publish(request, "6.5.0");
  await publish(request, "6.6.0");
  await pin(request, "6.5.0");
  await pin(request, "6.6.0", "procurement-planning");
  const panel = await open(page);
  const result = panel.getByRole("region", { name: "Synthetic dependency result", exact: true });
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toBeVisible();
  let release: (() => void) | undefined;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(`**${questionPath}`, async route => {
    await gate;
    await route.fulfill({
      status: 503,
      headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
      body: JSON.stringify({ detail: "Synthetic evidence is unavailable." }),
    });
  });
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toHaveCount(0);
  await expect(panel.getByRole("button", { name: "Close assignments", exact: true })).toBeDisabled();
  await expect(panel.getByLabel("Use case", { exact: true })).toBeDisabled();
  release!();
  await expect(panel.getByRole("alert")).toContainText("Synthetic evidence is unavailable.");
  await expect(result).toHaveCount(0);
  await panel.getByLabel("Use case", { exact: true }).selectOption("procurement-planning");
  await expect(panel.getByRole("alert")).toHaveCount(0);
  await panel.getByRole("button", { name: "Run synthetic question", exact: true }).click();
  await expect(result).toContainText(`${catalogId} / 6.6.0`);
  await panel.getByLabel("Use case", { exact: true }).selectOption(useCaseId);
  await expect(result).toHaveCount(0);
  await panel.getByRole("button", { name: "Close assignments", exact: true }).click();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-editor");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  await expect(result).toHaveCount(0);
});
