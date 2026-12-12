import { expect, test } from "@playwright/test";
import type { APIRequestContext, Locator, Page } from "@playwright/test";

const collection = "/catalogs/quartermaster-supply-chain/versions";
const headers = { "X-Demo-Actor": "demo-editor" };

async function newVersion(request: APIRequestContext, version: string) {
  const { catalog } = await (await request.get(`${collection}/0.1.0`, { headers })).json();
  catalog.catalog_version = version;
  expect((await request.post(collection, { headers, data: { catalog } })).status()).toBe(201);
  return catalog;
}

async function editVersion(page: Page, version: string) {
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await page.getByRole("button", { name: "Edit draft", exact: true }).click();
  return page.getByRole("form", { name: "Draft editor" });
}

async function propertyFields(group: Locator, id: string, name: string, column: string) {
  await group.getByLabel("New property ID", { exact: true }).fill(id);
  await group.getByLabel("New property name", { exact: true }).fill(name);
  await group.getByLabel("New property description", { exact: true }).fill(`Synthetic ${name.toLowerCase()} declaration.`);
  await group.getByLabel("New property null semantics", { exact: true }).fill("Missing values remain unknown.");
  await group.getByLabel("New property mapped column", { exact: true }).fill(column);
}

async function definitionFields(group: Locator, id: string, name: string, object: string) {
  await group.getByLabel("New definition ID", { exact: true }).fill(id);
  await group.getByLabel("New definition name", { exact: true }).fill(name);
  await group.getByLabel("New definition description", { exact: true }).fill(`Synthetic ${name.toLowerCase()} type.`);
  await group.getByLabel("New definition grain", { exact: true }).fill("One complete source-qualified key in the selected snapshot.");
  await group.getByLabel("Mapped object schema", { exact: true }).fill("dbo");
  await group.getByLabel("Mapped object name", { exact: true }).fill(object);
}

test("stages a composite-key entity, properties and a relationship, then saves and resets review", async ({ page, request }) => {
  const original = await newVersion(request, "4.0.0");
  for (const [action, role] of [["validate", "editor"], ["review", "reviewer"]]) {
    expect((await request.post(`${collection}/4.0.0/${action}`, {
      headers: { "X-Demo-Actor": `demo-${role}` }, data: { expected_revision: 1 },
    })).status()).toBe(204);
  }
  const form = await editVersion(page, "4.0.0");
  await form.getByLabel("Change summary", { exact: true }).fill("Add synthetic assets and part dependencies.");
  await form.getByRole("button", { name: "New entity type", exact: true }).click();
  const entity = form.getByRole("group", { name: "New entity type", exact: true });
  await definitionFields(entity, "part", "Asset", "qm_synthetic_assets");
  const first = entity.getByRole("group", { name: "New property 1", exact: true });
  await propertyFields(first, "site-id", "Site identifier", "SiteId");
  await expect(first.getByLabel("New property nullable", { exact: true })).toBeDisabled();
  await entity.getByRole("button", { name: "Add to draft", exact: true }).click();
  await expect(entity.getByRole("alert")).toContainText("definition ID already exists");
  await entity.getByLabel("New definition ID", { exact: true }).fill("asset");
  await first.getByLabel("Part of entity key", { exact: true }).uncheck();
  await entity.getByRole("button", { name: "Add to draft", exact: true }).click();
  await expect(entity.getByRole("alert")).toContainText("at least one non-nullable key");
  await first.getByLabel("Part of entity key", { exact: true }).check();
  await entity.getByRole("button", { name: "Add pending property", exact: true }).click();
  const second = entity.getByRole("group", { name: "New property 2", exact: true });
  await propertyFields(second, "asset-id", "Asset identifier", "AssetId");
  await second.getByLabel("Part of entity key", { exact: true }).check();
  await entity.getByRole("button", { name: "Add to draft", exact: true }).click();
  await expect(entity).toHaveCount(0);
  await expect(form.getByLabel("Definition to edit", { exact: true })).toHaveValue("entity:asset");
  await expect(form.getByLabel("Definition to edit", { exact: true })).toBeFocused();
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  const unsaved = await (await request.get(`${collection}/4.0.0`, { headers })).json();
  expect(unsaved.revision).toBe(1);
  expect(unsaved.state).toBe("reviewed");
  expect(unsaved.catalog.entity_types).toHaveLength(3);
  await form.getByRole("button", { name: "New property", exact: true }).click();
  const property = form.getByRole("group", { name: "New property", exact: true });
  await propertyFields(property, "status", "Asset status", "AssetStatus");
  await property.getByLabel("New property nullable", { exact: true }).check();
  await property.getByRole("button", { name: "Add to draft", exact: true }).click();
  await form.getByRole("button", { name: "New relationship", exact: true }).click();
  const relationship = form.getByRole("group", { name: "New relationship", exact: true });
  await definitionFields(relationship, "uses-part", "Uses part", "qm_synthetic_asset_parts");
  await relationship.getByLabel("Source entity type", { exact: true }).selectOption("asset");
  await relationship.getByLabel("Target entity type", { exact: true }).selectOption("part");
  await relationship.getByLabel("Source key column: site-id", { exact: true }).fill("SiteId");
  await relationship.getByLabel("Target key column: part-number", { exact: true }).fill("PartNumber");
  await relationship.getByRole("button", { name: "Add to draft", exact: true }).click();
  await expect(relationship).toBeVisible();
  expect(await relationship.getByLabel("Source key column: asset-id", { exact: true })
    .evaluate(element => (element as HTMLInputElement).validity.valueMissing)).toBe(true);
  await relationship.getByLabel("Source key column: asset-id", { exact: true }).fill("AssetId");
  await relationship.getByLabel("Targets per source", { exact: true }).selectOption("zero-or-many");
  await relationship.getByLabel("Sources per target", { exact: true }).selectOption("zero-or-many");
  await relationship.getByRole("button", { name: "Add pending property", exact: true }).click();
  const quantity = relationship.getByRole("group", { name: "New property 1", exact: true });
  await propertyFields(quantity, "quantity", "Required quantity", "Quantity");
  await quantity.getByLabel("New property data type", { exact: true }).selectOption("number");
  await quantity.getByLabel("New property unit (blank = not declared)", { exact: true }).fill("each");
  await relationship.getByRole("button", { name: "Add to draft", exact: true }).click();
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  await expect(page.locator(".react-flow__node")).toHaveCount(4);
  await expect(page.locator(".react-flow__edge")).toHaveCount(3);
  const saved = await (await request.get(`${collection}/4.0.0`, { headers })).json();
  expect(saved.revision).toBe(2);
  expect(saved.catalog.governance.reviewed_by).toBeNull();
  expect(saved.catalog.entity_types.slice(0, 3)).toEqual(original.entity_types);
  expect(saved.catalog.relationship_types.slice(0, 2)).toEqual(original.relationship_types);
  expect(saved.catalog.sources).toEqual(original.sources);
  expect(saved.catalog.entity_types[3]).toMatchObject({
    id: "asset", key: ["site-id", "asset-id"],
    binding: { property_columns: { "site-id": "SiteId", "asset-id": "AssetId", status: "AssetStatus" } },
  });
  expect(saved.catalog.entity_types[3].properties[2]).toMatchObject({ id: "status", nullable: true });
  expect(saved.catalog.relationship_types[2]).toMatchObject({
    id: "uses-part", source: { entity_type_id: "asset", key_columns: { "site-id": "SiteId", "asset-id": "AssetId" } },
    target: { entity_type_id: "part", key_columns: { "part-number": "PartNumber" } },
    cardinality: { targets_per_source: "zero-or-many", sources_per_target: "zero-or-many" },
    properties: [{ id: "quantity", data_type: "number", unit: "each" }],
  });
});

test("rejects duplicate properties and invalid columns, and preserves staged additions on save conflicts", async ({ page, request }) => {
  const catalog = await newVersion(request, "4.1.0");
  const form = await editVersion(page, "4.1.0");
  await form.getByLabel("Definition to edit", { exact: true }).selectOption("relationship:requires");
  await form.getByRole("button", { name: "New property", exact: true }).click();
  const property = form.getByRole("group", { name: "New property", exact: true });
  await propertyFields(property, "bom-quantity", "Lead time", "LeadDays");
  await property.getByRole("button", { name: "Add to draft", exact: true }).click();
  await expect(property.getByRole("alert")).toContainText("property ID already exists");
  await property.getByLabel("New property ID", { exact: true }).fill("lead-days");
  await property.getByLabel("New property mapped column", { exact: true }).fill("Bad column");
  await property.getByRole("button", { name: "Add to draft", exact: true }).click();
  expect(await property.getByLabel("New property mapped column", { exact: true })
    .evaluate(element => (element as HTMLInputElement).validity.customError)).toBe(true);
  await property.getByLabel("New property mapped column", { exact: true }).fill("LeadDays");
  await property.getByRole("button", { name: "Add to draft", exact: true }).click();
  const staged = form.getByRole("group", { name: "lead-days", exact: true });
  await expect(staged.getByLabel("Property name", { exact: true })).toHaveValue("Lead time");
  catalog.description = "External metadata change while a new property was staged.";
  expect((await request.put(`${collection}/4.1.0`, { headers, data: { catalog, expected_revision: 1 } })).status()).toBe(200);
  await form.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("No overwrite or automatic retry");
  await expect(staged.getByLabel("Property name", { exact: true })).toHaveValue("Lead time");
  await expect(form.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  const stored = await (await request.get(`${collection}/4.1.0`, { headers })).json();
  expect(stored.catalog.relationship_types).toEqual(catalog.relationship_types);
  page.once("dialog", dialog => dialog.accept());
  await form.getByRole("button", { name: "Reload stored draft", exact: true }).click();
  await expect(form).toHaveCount(0);
  expect((await (await request.get(`${collection}/4.1.0/history`, { headers })).json()).events).toHaveLength(2);
});

test("restricts endpoints to one source and protects unfinished additions on narrow screens", async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const catalog = await newVersion(request, "4.2.0");
  const source = structuredClone(catalog.sources[0]);
  source.id = "secondary-source";
  catalog.sources.push(source);
  const external = structuredClone(catalog.entity_types[0]);
  external.id = "external";
  external.name = "External entity";
  external.binding.source_id = source.id;
  catalog.entity_types.push(external);
  expect((await request.put(`${collection}/4.2.0`, { headers, data: { catalog, expected_revision: 1 } })).status()).toBe(200);
  const form = await editVersion(page, "4.2.0");
  await form.getByRole("button", { name: "New relationship", exact: true }).click();
  const relationship = form.getByRole("group", { name: "New relationship", exact: true });
  await expect(relationship.getByLabel("Source entity type", { exact: true }).locator('option[value="external"]')).toHaveCount(0);
  await relationship.getByLabel("Source entity type", { exact: true }).selectOption("supplier");
  await relationship.getByLabel("Target entity type", { exact: true }).selectOption("part");
  await relationship.getByLabel("Source key column: supplier-id", { exact: true }).fill("SupplierId");
  await relationship.getByLabel("Target key column: part-number", { exact: true }).fill("PartNumber");
  await relationship.getByLabel("Source entity type", { exact: true }).selectOption("program");
  await expect(relationship.getByLabel("Source key column: program-id", { exact: true })).toHaveValue("");
  await expect(relationship.getByLabel("Target key column: part-number", { exact: true })).toHaveValue("PartNumber");
  await relationship.getByLabel("Existing catalog source", { exact: true }).selectOption("secondary-source");
  await expect(relationship.getByLabel("Source entity type", { exact: true })).toHaveValue("");
  await expect(relationship.getByLabel("Target entity type", { exact: true })).toHaveValue("");
  await expect(relationship.getByLabel("Source entity type", { exact: true }).locator('option[value="supplier"]')).toHaveCount(0);
  await relationship.getByLabel("Source entity type", { exact: true }).selectOption("external");
  await relationship.getByLabel("Source key column: supplier-id", { exact: true }).fill("ExternalId");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(form.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  page.once("dialog", dialog => dialog.dismiss());
  await relationship.getByRole("button", { name: "Cancel addition", exact: true }).click();
  await expect(relationship.getByLabel("Source key column: supplier-id", { exact: true })).toHaveValue("ExternalId");
  page.once("dialog", dialog => dialog.dismiss());
  await form.getByRole("button", { name: "Cancel editing", exact: true }).click();
  await expect(relationship).toBeVisible();
  page.once("dialog", dialog => dialog.accept());
  await relationship.getByRole("button", { name: "Cancel addition", exact: true }).click();
  await expect(relationship).toHaveCount(0);
  await expect(form.getByLabel("Definition to edit", { exact: true })).toBeFocused();
  await expect(form.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
  expect((await (await request.get(`${collection}/4.2.0`, { headers })).json()).catalog).toEqual(catalog);
});
