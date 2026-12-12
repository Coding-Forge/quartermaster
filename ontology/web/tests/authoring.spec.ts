import { expect, test } from "@playwright/test";
import type { APIRequestContext, Page } from "@playwright/test";

const collection = "/catalogs/quartermaster-supply-chain/versions";
const headers = { "X-Demo-Actor": "demo-editor" };

async function createVersion(request: APIRequestContext, version: string) {
  const source = await request.get(`${collection}/0.1.0`, { headers });
  const { catalog } = await source.json();
  catalog.catalog_version = version;
  expect((await request.post(collection, { headers, data: { catalog } })).status()).toBe(201);
  return catalog;
}

async function openVersion(page: Page, version: string) {
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await expect(page.getByTestId("workflow-state")).toBeVisible();
}

test("copies a published version into a fresh draft without overwriting approval or source", async ({ page, request }) => {
  await createVersion(request, "1.0.0");
  for (const [action, role] of [["validate", "editor"], ["review", "reviewer"], ["publish", "publisher"]]) {
    expect((await request.post(`${collection}/1.0.0/${action}`, {
      headers: { "X-Demo-Actor": `demo-${role}` }, data: { expected_revision: 1 },
    })).status()).toBe(204);
  }
  const before = await (await request.get(`${collection}/1.0.0`, { headers })).json();
  await openVersion(page, "1.0.0");
  await expect(page.getByRole("button", { name: "Edit draft", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "New draft version", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("New catalog version", { exact: true }).fill("1.0.0");
  await form.getByLabel("Change summary", { exact: true }).fill("New draft copied from published version 1.0.0.");
  await form.getByRole("button", { name: "Create draft", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(form.getByLabel("New catalog version", { exact: true })).toHaveValue("1.0.0");
  await form.getByLabel("New catalog version", { exact: true }).fill("1.0.1");
  await form.getByRole("button", { name: "Create draft", exact: true }).click();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("1.0.1");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  const copy = await (await request.get(`${collection}/1.0.1`, { headers })).json();
  expect(copy.revision).toBe(1);
  expect(copy.catalog.governance).toMatchObject({
    status: "draft", reviewed_by: null, reviewed_at: null, published_at: null,
  });
  expect(copy.catalog.entity_types).toEqual(before.catalog.entity_types);
  expect(copy.catalog.sources).toEqual(before.catalog.sources);
  expect(await (await request.get(`${collection}/1.0.0`, { headers })).json()).toEqual(before);
});

test("edits definitions and property metadata, preserves bindings and clears review", async ({ page, request }) => {
  const original = await createVersion(request, "1.1.0");
  for (const [action, role] of [["validate", "editor"], ["review", "reviewer"]]) {
    expect((await request.post(`${collection}/1.1.0/${action}`, {
      headers: { "X-Demo-Actor": `demo-${role}` }, data: { expected_revision: 1 },
    })).status()).toBe(204);
  }
  await openVersion(page, "1.1.0");
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("Catalog description", { exact: true }).fill("Form-edited synthetic catalog.");
  await form.getByLabel("Change summary", { exact: true }).fill("Clarify supplier and BOM definitions.");
  await form.getByLabel("Definition name", { exact: true }).fill("Supplier organization");
  await expect(form.getByRole("checkbox")).toBeDisabled();
  await form.getByLabel("Definition to edit", { exact: true }).selectOption("entity:part");
  const flag = form.getByRole("group", { name: "sole-source", exact: true });
  await flag.getByLabel("Property description", { exact: true }).fill("Unknown classifications are not false.");
  await flag.getByRole("checkbox").check();
  await form.getByLabel("Definition to edit", { exact: true }).selectOption("relationship:requires");
  const quantity = form.getByRole("group", { name: "bom-quantity", exact: true });
  await quantity.getByLabel("Property name", { exact: true }).fill("Required BOM quantity");
  await quantity.getByLabel("Data type", { exact: true }).selectOption("number");
  await quantity.getByLabel("Unit (blank = not declared)", { exact: true }).fill("each");
  await quantity.getByLabel("Null semantics", { exact: true }).fill("Unknown quantities must remain unknown.");
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("form", { name: "Draft editor" })).toHaveCount(0);
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  await expect(page.getByRole("button", { name: "Inspect entity type: Supplier organization", exact: true })).toBeVisible();
  const saved = await (await request.get(`${collection}/1.1.0`, { headers })).json();
  expect(saved.revision).toBe(2);
  expect(saved.catalog.governance.reviewed_by).toBeNull();
  expect(saved.catalog.governance.reviewed_at).toBeNull();
  expect(saved.catalog.relationship_types[1].properties[1]).toMatchObject({
    id: "bom-quantity", name: "Required BOM quantity", data_type: "number", unit: "each",
    null_semantics: "Unknown quantities must remain unknown.",
  });
  expect(saved.catalog.entity_types[1].properties[1].nullable).toBe(true);
  for (const field of ["entity_types", "relationship_types"]) {
    expect(saved.catalog[field].map((item: { binding: unknown }) => item.binding))
      .toEqual(original[field].map((item: { binding: unknown }) => item.binding));
  }
  expect(saved.catalog.sources).toEqual(original.sources);
});

test("preserves input after server validation failure and permits a corrected save", async ({ page, request }) => {
  await createVersion(request, "1.2.0");
  await openVersion(page, "1.2.0");
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("Catalog name", { exact: true }).fill("   ");
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("name");
  await expect(form.getByLabel("Catalog name", { exact: true })).toHaveValue("   ");
  expect((await (await request.get(`${collection}/1.2.0`, { headers })).json()).revision).toBe(1);
  await form.getByLabel("Catalog name", { exact: true }).fill("Corrected synthetic catalog");
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("form", { name: "Draft editor" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Corrected synthetic catalog", exact: true })).toBeVisible();
});

test("preserves stale edits without overwriting and requires confirmed reload", async ({ page, request }) => {
  const catalog = await createVersion(request, "1.3.0");
  await openVersion(page, "1.3.0");
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("Catalog name", { exact: true }).fill("My unsaved local edits");
  catalog.description = "Stored changes from a separate local editing request.";
  expect((await request.put(`${collection}/1.3.0`, {
    headers, data: { catalog, expected_revision: 1 },
  })).status()).toBe(200);
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("No overwrite or automatic retry");
  await expect(form.getByLabel("Catalog name", { exact: true })).toHaveValue("My unsaved local edits");
  await expect(form.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  page.once("dialog", dialog => dialog.dismiss());
  await form.getByRole("button", { name: "Reload stored draft", exact: true }).click();
  await expect(form).toBeVisible();
  page.once("dialog", dialog => dialog.accept());
  await form.getByRole("button", { name: "Reload stored draft", exact: true }).click();
  await expect(page.getByRole("form", { name: "Draft editor" })).toHaveCount(0);
  await expect(page.getByText("VERSION 1.3.0 / REVISION 2", { exact: true })).toBeVisible();
  await expect(page.getByText(catalog.description, { exact: true })).toBeVisible();
  const saved = await (await request.get(`${collection}/1.3.0`, { headers })).json();
  expect(saved.catalog.name).toBe(catalog.name);
  expect(saved.revision).toBe(2);
});

test("gates editors and protects unsaved forms from navigation or unconfirmed cancellation", async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await createVersion(request, "1.4.0");
  await openVersion(page, "1.4.0");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await expect(page.getByRole("button", { name: "New draft version", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Edit draft", exact: true })).toBeDisabled();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-editor");
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  const form = page.getByRole("form", { name: "Draft editor" });
  await form.getByLabel("Catalog name", { exact: true }).fill("Unsaved work to discard");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.getByLabel("Test identity", { exact: true })).toBeDisabled();
  await expect(page.getByLabel("Version", { exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Refresh", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Validate", exact: true })).toBeDisabled();
  page.once("dialog", dialog => dialog.dismiss());
  await form.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(form.getByLabel("Catalog name", { exact: true })).toHaveValue("Unsaved work to discard");
  page.once("dialog", dialog => dialog.accept());
  await form.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(page.getByRole("form", { name: "Draft editor" })).toHaveCount(0);
  await expect(page.getByLabel("Test identity", { exact: true })).toBeEnabled();
  expect((await (await request.get(`${collection}/1.4.0`, { headers })).json()).revision).toBe(1);
});

test("fails closed when the authoritative catalog schema cannot be loaded", async ({ page }) => {
  await page.route("**/catalog-schema", route => route.fulfill({
    status: 503,
    headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
    body: JSON.stringify({ detail: "Local schema is unavailable." }),
  }));
  await openVersion(page, "0.1.0");
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Cannot load the catalog schema");
  await expect(page.getByRole("button", { name: "Save draft", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(page.getByRole("region", { name: "Draft authoring" })).toHaveCount(0);
});
