import { expect, test } from "@playwright/test";
import type { APIRequestContext, Page } from "@playwright/test";

const catalogId = "quartermaster-supply-chain";
const collection = `/catalogs/${catalogId}/versions`;
const headers = (role = "editor") => ({ "X-Demo-Actor": `demo-${role}` });
const useCasePath = (id = "supply-chain-impact") => `/use-cases/${id}`;

async function createVersion(request: APIRequestContext, version: string, publish = true) {
  const source = await request.get(`${collection}/0.1.0`, { headers: headers() });
  const { catalog } = await source.json();
  catalog.catalog_version = version;
  expect((await request.post(collection, { headers: headers(), data: { catalog } })).status()).toBe(201);
  if (publish) {
    for (const [action, role] of [["validate", "editor"], ["review", "reviewer"], ["publish", "publisher"]]) {
      expect((await request.post(`${collection}/${version}/${action}`, {
        headers: headers(role), data: { expected_revision: 1 },
      })).status()).toBe(204);
    }
  }
}

async function currentAssignment(request: APIRequestContext, id = "supply-chain-impact") {
  const result = await request.get(`${useCasePath(id)}/assignment`, { headers: headers() });
  expect(result.status()).toBe(200);
  return result.json();
}

async function openAssignments(page: Page, id = "supply-chain-impact", role = "publisher") {
  await page.goto("/");
  await page.getByLabel("Test identity", { exact: true }).selectOption(`demo-${role}`);
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  const panel = page.getByRole("region", { name: "Use-case assignments", exact: true });
  await panel.getByLabel("Use case", { exact: true }).selectOption(id);
  await expect(panel.getByTestId("assignment-summary")).toBeVisible();
  return panel;
}

test("pins only an explicitly chosen published version with role checks and an audit trail", async ({ page, request }) => {
  await createVersion(request, "5.1.0");
  await createVersion(request, "5.2.0");
  await createVersion(request, "5.3.0", false);
  await createVersion(request, "5.4.0");
  expect((await request.post(`${collection}/5.4.0/retire`, {
    headers: headers("publisher"), data: { expected_revision: 1 },
  })).status()).toBe(204);
  const before = await currentAssignment(request);
  const panel = await openAssignments(page);
  await expect(page.getByLabel("Test identity", { exact: true })).toBeDisabled();
  await panel.getByRole("button", { name: "Assign ontology", exact: true }).click();
  await panel.getByLabel("Assigned catalog", { exact: true }).selectOption(catalogId);
  const version = panel.getByLabel("Published version", { exact: true });
  await expect(version).toBeEnabled();
  await expect(version).toHaveValue("");
  await expect(panel.getByRole("button", { name: "Save assignment", exact: true })).toBeDisabled();
  const options = await version.locator("option").allTextContents();
  expect(options).toContain("5.1.0");
  expect(options).toContain("5.2.0");
  expect(options).not.toContain("5.3.0");
  expect(options).not.toContain("5.4.0");
  await version.selectOption("5.1.0");
  page.once("dialog", dialog => dialog.dismiss());
  await panel.getByRole("button", { name: "Save assignment", exact: true }).click();
  expect(await currentAssignment(request)).toEqual(before);
  page.once("dialog", dialog => dialog.accept());
  await panel.getByRole("button", { name: "Save assignment", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText(`${catalogId} / 5.1.0`);
  expect((await currentAssignment(request)).catalog_version).toBe("5.1.0");
  await expect(panel.locator(".audit li")).toHaveCount(1);
  await panel.getByRole("button", { name: "Close assignments", exact: true }).click();
  await expect(page.getByRole("button", { name: "Use-case assignments", exact: true })).toBeFocused();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  await panel.getByLabel("Use case", { exact: true }).selectOption("supply-chain-impact");
  await expect(panel.getByRole("button", { name: "Change assignment", exact: true })).toBeDisabled();
  await expect(panel.getByRole("button", { name: "Unassign ontology", exact: true })).toBeDisabled();
  await panel.getByRole("button", { name: "Check pinned release", exact: true }).click();
  await expect(panel.getByRole("status", { name: "Assignment result" })).toContainText(`${catalogId} / 5.1.0`);
  await panel.getByRole("button", { name: "Close assignments", exact: true }).click();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-publisher");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  await panel.getByLabel("Use case", { exact: true }).selectOption("supply-chain-impact");
  page.once("dialog", dialog => dialog.accept());
  await panel.getByRole("button", { name: "Unassign ontology", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unassigned");
  await expect(panel.locator(".audit li")).toHaveCount(2);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("preserves stale selections without retrying and confirms discarding assignment edits", async ({ page, request }) => {
  await createVersion(request, "5.5.0");
  await createVersion(request, "5.6.0");
  const path = useCasePath("procurement-planning");
  const before = await currentAssignment(request, "procurement-planning");
  const panel = await openAssignments(page, "procurement-planning");
  await panel.getByRole("button", { name: "Assign ontology", exact: true }).click();
  await panel.getByLabel("Assigned catalog", { exact: true }).selectOption(catalogId);
  await panel.getByLabel("Published version", { exact: true }).selectOption("5.5.0");
  expect((await request.put(`${path}/assignment`, {
    headers: headers("publisher"),
    data: { expected_revision: before.revision, catalog_id: catalogId, catalog_version: "5.6.0" },
  })).status()).toBe(200);
  const writes: string[] = [];
  page.on("request", event => { if (event.method() === "PUT") writes.push(event.url()); });
  page.once("dialog", dialog => dialog.accept());
  await panel.getByRole("button", { name: "Save assignment", exact: true }).click();
  await expect(panel.getByRole("alert")).toContainText("Your selection is preserved");
  await expect(panel.getByLabel("Published version", { exact: true })).toHaveValue("5.5.0");
  await expect(panel.getByRole("button", { name: "Save assignment", exact: true })).toBeDisabled();
  expect(writes).toHaveLength(1);
  expect((await currentAssignment(request, "procurement-planning")).catalog_version).toBe("5.6.0");
  page.once("dialog", dialog => dialog.dismiss());
  await panel.getByRole("button", { name: "Reload stored assignment", exact: true }).click();
  await expect(panel.getByLabel("Published version", { exact: true })).toHaveValue("5.5.0");
  page.once("dialog", dialog => dialog.accept());
  await panel.getByRole("button", { name: "Reload stored assignment", exact: true }).click();
  await expect(panel.getByTestId("assignment-summary")).toContainText(`${catalogId} / 5.6.0`);
  await panel.getByRole("button", { name: "Change assignment", exact: true }).click();
  await panel.getByLabel("Assigned catalog", { exact: true }).selectOption(catalogId);
  page.once("dialog", dialog => dialog.dismiss());
  await panel.getByRole("button", { name: "Cancel assignment editing", exact: true }).click();
  await expect(panel.getByLabel("Assigned catalog", { exact: true })).toHaveValue(catalogId);
  page.once("dialog", dialog => dialog.accept());
  await panel.getByRole("button", { name: "Cancel assignment editing", exact: true }).click();
  await expect(panel.getByRole("form", { name: "Use-case assignment editor" })).toHaveCount(0);
});

test("blocks retired pins without falling back and hides assignment details after an API failure", async ({ page, request }) => {
  await createVersion(request, "5.7.0");
  await createVersion(request, "5.8.0");
  const path = useCasePath();
  const before = await currentAssignment(request);
  expect((await request.put(`${path}/assignment`, {
    headers: headers("publisher"),
    data: { expected_revision: before.revision, catalog_id: catalogId, catalog_version: "5.7.0" },
  })).status()).toBe(200);
  const panel = await openAssignments(page);
  await expect(panel.getByTestId("assignment-summary")).toContainText("Published target");
  expect((await request.post(`${collection}/5.7.0/retire`, {
    headers: headers("publisher"), data: { expected_revision: 1 },
  })).status()).toBe(204);
  await panel.getByRole("button", { name: "Check pinned release", exact: true }).click();
  await expect(panel.getByRole("status", { name: "Assignment result" })).toContainText("No fallback version");
  await expect(panel.getByTestId("assignment-summary")).toContainText("Unavailable target: retired");
  expect((await currentAssignment(request)).catalog_version).toBe("5.7.0");
  expect((await request.get(`${path}/published`, { headers: headers() })).status()).toBe(409);
  await page.route(`**${path}/assignment`, route => route.fulfill({
    status: 503,
    headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
    body: JSON.stringify({ detail: "Local catalog storage is unavailable." }),
  }));
  await panel.getByRole("button", { name: "Reload assignment", exact: true }).click();
  await expect(panel.getByRole("alert")).toContainText("No previous assignment is shown");
  await expect(panel.getByTestId("assignment-summary")).toHaveCount(0);
  await expect(panel.locator(".audit li")).toHaveCount(0);
});

test("explains startup admission when no use cases are approved", async ({ page }) => {
  await page.route("**/identity", async route => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), use_case_ids: [] } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Use-case assignments", exact: true }).click();
  const panel = page.getByRole("region", { name: "Use-case assignments", exact: true });
  await expect(panel).toContainText("No use cases are admitted.");
  await expect(panel).toContainText("--use-case-id supply-chain-impact");
  await expect(panel.getByRole("button", { name: "Assign ontology", exact: true })).toHaveCount(0);
});
