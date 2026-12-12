import { expect, test } from "@playwright/test";

const sourceId = "quartermaster-supply-chain";
const collection = `/catalogs/${sourceId}/versions`;
const headers = { "X-Demo-Actor": "demo-editor" };

test("copies into a separate ontology, rejects stale sources, and isolates versions and releases", async ({ page, request }) => {
  const { catalog } = await (await request.get(`${collection}/0.1.0`, { headers })).json();
  catalog.catalog_version = "3.0.0";
  expect((await request.post(collection, { headers, data: { catalog } })).status()).toBe(201);
  const original = await (await request.get(`${collection}/3.0.0`, { headers })).json();
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("3.0.0");
  await page.getByRole("button", { name: "New ontology", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("New ontology ID", { exact: true }).selectOption("synthetic-maintenance");
  await form.getByLabel("New catalog version", { exact: true }).fill("0.1.0");
  await form.getByLabel("Catalog name", { exact: true }).fill("Synthetic maintenance template");
  await form.getByLabel("Change summary", { exact: true }).fill("Start a separate ontology from the supply-chain template.");
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  await expect(form.getByLabel("Definition to edit", { exact: true })).toHaveCount(0);
  catalog.description = "Source metadata changed before copying.";
  expect((await request.put(`${collection}/3.0.0`, {
    headers, data: { catalog, expected_revision: 1 },
  })).status()).toBe(200);
  await form.getByRole("button", { name: "Create ontology", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("expected revision");
  await expect(form.getByLabel("Catalog name", { exact: true })).toHaveValue("Synthetic maintenance template");
  expect((await (await request.get("/catalogs/synthetic-maintenance/versions", { headers })).json()).versions).toEqual([]);
  page.once("dialog", dialog => dialog.accept());
  await form.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(page.getByText("VERSION 3.0.0 / REVISION 2", { exact: true })).toBeVisible();
  const sourceBefore = await (await request.get(`${collection}/3.0.0`, { headers })).json();
  const historyBefore = await (await request.get(`${collection}/3.0.0/history`, { headers })).json();
  await page.getByRole("button", { name: "New ontology", exact: true }).click();
  await form.getByLabel("New ontology ID", { exact: true }).selectOption("synthetic-maintenance");
  await form.getByLabel("New catalog version", { exact: true }).fill("0.1.0");
  await form.getByLabel("Catalog name", { exact: true }).fill("Synthetic maintenance template");
  await form.getByLabel("Change summary", { exact: true }).fill("Create a separate template catalog.");
  await form.getByRole("button", { name: "Create ontology", exact: true }).click();
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveValue("synthetic-maintenance");
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("0.1.0");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  const copy = await (await request.get("/catalogs/synthetic-maintenance/versions/0.1.0", { headers })).json();
  expect(copy.revision).toBe(1);
  expect(copy.catalog.entity_types).toEqual(original.catalog.entity_types);
  expect(copy.catalog.sources).toEqual(original.catalog.sources);
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  await form.getByLabel("Catalog description", { exact: true }).fill("Independent maintenance catalog metadata.");
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(form).toHaveCount(0);
  await page.getByRole("button", { name: "New draft version", exact: true }).click();
  await form.getByLabel("New catalog version", { exact: true }).fill("0.2.0");
  await form.getByLabel("Change summary", { exact: true }).fill("Prepare another independent version.");
  await form.getByRole("button", { name: "Create draft", exact: true }).click();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("0.2.0");
  await page.getByRole("button", { name: "Validate", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("validated");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await expect(page.getByRole("button", { name: "New ontology", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("reviewed");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-publisher");
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("published");
  await page.getByLabel("Catalog", { exact: true }).selectOption(sourceId);
  await page.getByLabel("Version", { exact: true }).selectOption("3.0.0");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  expect(await (await request.get(`${collection}/3.0.0`, { headers })).json()).toEqual(sourceBefore);
  expect(await (await request.get(`${collection}/3.0.0/history`, { headers })).json()).toEqual(historyBefore);
});

test("preserves duplicate-catalog input on narrow screens and clears stale graphs on catalog failure", async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  expect((await request.post("/catalogs/synthetic-procurement", { headers, data: {
    source_catalog_id: sourceId, source_version: "0.1.0", expected_revision: 1,
    catalog_version: "1.0.0", name: "Synthetic procurement template",
    description: "Copied synthetic definitions.", change_summary: "Create a template catalog.",
  } })).status()).toBe(201);
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await page.getByRole("button", { name: "New ontology", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("New ontology ID", { exact: true }).selectOption("synthetic-procurement");
  await form.getByLabel("New catalog version", { exact: true }).fill("2.0.0");
  await form.getByLabel("Catalog name", { exact: true }).fill("Must not overwrite an existing ontology");
  await form.getByLabel("Change summary", { exact: true }).fill("Test duplicate-catalog protection.");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await form.getByRole("button", { name: "Create ontology", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Catalog already exists");
  await expect(form.getByLabel("Catalog name", { exact: true })).toHaveValue("Must not overwrite an existing ontology");
  expect((await (await request.get("/catalogs/synthetic-procurement/versions", { headers })).json())
    .versions.map((item: { catalog_version: string }) => item.catalog_version)).toEqual(["1.0.0"]);
  page.once("dialog", dialog => dialog.accept());
  await form.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  await page.route("**/catalogs/synthetic-procurement/versions", route => route.fulfill({
    status: 503,
    headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
    body: JSON.stringify({ detail: "Local catalog storage is unavailable." }),
  }));
  await page.getByLabel("Catalog", { exact: true }).selectOption("synthetic-procurement");
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  await expect(page.getByRole("alert")).toContainText("Local catalog storage is unavailable");
  await page.getByLabel("Catalog", { exact: true }).selectOption(sourceId);
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
});
