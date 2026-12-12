import { expect, test } from "@playwright/test";
import type { APIRequestContext } from "@playwright/test";

const collection = "/catalogs/quartermaster-supply-chain/versions";
const seeded = `${collection}/0.1.0`;
const headers = { "X-Demo-Actor": "demo-editor" };

async function createVersion(request: APIRequestContext, version: string) {
  const source = await request.get(seeded, { headers });
  const { catalog } = await source.json();
  catalog.catalog_version = version;
  const result = await request.post(collection, { headers, data: { catalog } });
  expect(result.status()).toBe(201);
  return catalog;
}

test("browses definitions and the read-only diagram without external assets", async ({ page }) => {
  const external: string[] = [];
  page.on("request", request => {
    if (!request.url().startsWith("http://127.0.0.1:8772/")) external.push(request.url());
  });
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  await expect(page.getByRole("heading", { name: "Ontology catalog", exact: true })).toBeVisible();
  await expect(page.getByText("Test identities only \u2014 not sign-in.", { exact: true })).toBeVisible();
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  await expect(page.locator(".react-flow__edge")).toHaveCount(2);
  await page.getByRole("button", { name: "Inspect entity type: Part", exact: true }).click();
  const details = page.getByRole("complementary", { name: "Definition details" });
  await expect(details.getByRole("heading", { name: "Part", exact: true })).toBeVisible();
  await expect(details.getByText("Sole-source flag", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Inspect relationship type: Requires", exact: true }).click();
  await expect(details.getByText("BOM quantity", { exact: true })).toBeVisible();
  await expect(details.getByText("Unit: Not declared", { exact: false })).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Publish", exact: true })).toBeDisabled();
  expect(external).toEqual([]);
});

test("expands the map and rearranges view-only nodes without catalog writes", async ({ page, request }) => {
  const before = await (await request.get(seeded, { headers })).json();
  const historyBefore = await (await request.get(`${seeded}/history`, { headers })).json();
  const writes: string[] = [];
  page.on("request", event => {
    if (!["GET", "HEAD"].includes(event.method())) writes.push(`${event.method()} ${event.url()}`);
  });
  await page.goto("/");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  const canvas = page.locator(".canvas");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  const embedded = await canvas.boundingBox();
  if (!embedded) throw new Error("Missing graph canvas");
  await page.getByRole("button", { name: "Expand map", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Relationship map", exact: true });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Collapse map", exact: true })).toBeFocused();
  await expect.poll(async () => (await canvas.boundingBox())!.width).toBeGreaterThan(embedded.width);
  expect((await canvas.boundingBox())!.height).toBeGreaterThan(embedded.height);
  await page.keyboard.press("Tab");
  expect(await dialog.evaluate(element => element.contains(document.activeElement))).toBe(true);
  await dialog.getByRole("button", { name: "Fit View", exact: true }).click();
  const node = dialog.locator(".react-flow__node").first();
  // Wait for fit/resize to settle before capturing drag coordinates.
  await node.click({ trial: true });
  const position = await node.evaluate(element => (element as HTMLElement).style.transform);
  const paths = await dialog.locator(".react-flow__edge-path").evaluateAll(elements => elements.map(element => element.getAttribute("d")));
  const box = await node.boundingBox();
  if (!box) throw new Error("Missing graph node");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 80, box.y + box.height / 2 + 50, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => node.evaluate(element => (element as HTMLElement).style.transform)).not.toBe(position);
  const moved = await node.evaluate(element => (element as HTMLElement).style.transform);
  await expect.poll(() => dialog.locator(".react-flow__edge-path").evaluateAll(elements => elements.map(element => element.getAttribute("d")))).not.toEqual(paths);
  await node.focus();
  await page.keyboard.press("Delete");
  await expect(dialog.locator(".react-flow__node")).toHaveCount(3);
  await expect(dialog.locator(".react-flow__edge")).toHaveCount(2);
  await expect(dialog.locator(".react-flow__handle.connectable")).toHaveCount(0);
  await expect(dialog.locator(".react-flow__edgeupdater")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(page.getByRole("button", { name: "Expand map", exact: true })).toBeFocused();
  await expect.poll(() => page.locator(".react-flow__node").first().evaluate(element => (element as HTMLElement).style.transform)).toBe(moved);
  await page.getByRole("button", { name: "Expand map", exact: true }).click();
  await expect(dialog).toBeVisible();
  await page.getByRole("button", { name: "Collapse map", exact: true }).click();
  await expect(dialog).not.toBeVisible();
  expect(await page.evaluate(() => document.body.style.overflow)).toBe("");
  expect(writes).toEqual([]);
  expect(await (await request.get(seeded, { headers })).json()).toEqual(before);
  expect(await (await request.get(`${seeded}/history`, { headers })).json()).toEqual(historyBefore);
});

test("runs role-specific lifecycle actions and confirms release operations", async ({ page, request }) => {
  await createVersion(request, "0.2.0");
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.2.0");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  await page.getByRole("button", { name: "Validate", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("validated");
  await expect(page.getByRole("button", { name: "Review", exact: true })).toBeDisabled();
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("reviewed");
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-publisher");
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("published");
  page.once("dialog", dialog => dialog.dismiss());
  await page.getByRole("button", { name: "Retire", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("published");
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Retire", exact: true }).click();
  await expect(page.getByTestId("workflow-state")).toHaveText("retired");
  await expect(page.locator(".audit li")).toHaveCount(5);
  const response = await request.get(`${collection}/0.2.0/published`, { headers });
  expect(response.status()).toBe(409);
});

test("reloads stale revisions without retrying a lifecycle action", async ({ page, request }) => {
  const catalog = await createVersion(request, "0.3.0");
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.3.0");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  catalog.description = "A revised definition from another local editor.";
  const edit = await request.put(`${collection}/0.3.0`, {
    headers, data: { catalog, expected_revision: 1 },
  });
  expect(edit.status()).toBe(200);
  await page.getByRole("button", { name: "Validate", exact: true }).click();
  await expect(page.getByRole("status", { name: "Action result" })).toContainText("your action was not retried");
  await expect(page.getByTestId("workflow-state")).toHaveText("draft");
  await expect(page.getByText("VERSION 0.3.0 / REVISION 2", { exact: true })).toBeVisible();
  const events = await request.get(`${collection}/0.3.0/history`, { headers });
  expect((await events.json()).events.map((event: { action: string }) => event.action)).toEqual([
    "save-draft", "save-draft",
  ]);
});

test("clears the old graph on identity changes and API failure", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  let release: (() => void) | undefined;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/identity", async route => {
    if (route.request().headers()["x-demo-actor"] === "demo-reviewer") {
      await gate;
      await route.fulfill({
        status: 503,
        headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
        body: JSON.stringify({ detail: "Local catalog storage is unavailable." }),
      });
    } else await route.continue();
  });
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-reviewer");
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  release!();
  await expect(page.getByRole("alert")).toContainText("Local catalog storage is unavailable.");
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  await page.getByLabel("Test identity", { exact: true }).selectOption("demo-editor");
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
});

test("shows empty versions and remains usable on a narrow screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route(`**${collection}`, route => route.fulfill({
    headers: { "X-Ontology-Mode": "local-test-identities", "Content-Type": "application/json" },
    body: JSON.stringify({ versions: [] }),
  }));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "No catalog versions available" })).toBeVisible();
  await expect(page.locator(".react-flow__node")).toHaveCount(0);
  await page.unroute(`**${collection}`);
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
  await expect(page.locator(".react-flow__node")).toHaveCount(3);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: "Expand map", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Relationship map", exact: true });
  await expect(dialog).toBeVisible();
  const bounds = await dialog.boundingBox();
  if (!bounds) throw new Error("Missing expanded graph");
  expect(bounds.x).toBeGreaterThanOrEqual(0);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(390);
  expect(bounds.y + bounds.height).toBeLessThanOrEqual(844);
  expect(await dialog.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true);
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
});
