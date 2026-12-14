import { expect, test } from "@playwright/test";
import type { Locator, Page, Request } from "@playwright/test";
import { createHash } from "node:crypto";

// Only public, initial-load fixture scenarios are used. No implementation exports,
// response interception, browser fixture globals, or authenticated API is needed.
const warning = "Offline synthetic fixture — not authenticated / no live connection";
const catalogLane = (page: Page) => page.getByRole("region", { name: "Catalog inspection", exact: true });
const caseLane = (page: Page) => page.getByRole("region", { name: "Use-case inspection", exact: true });
const catalogHistory = (page: Page) => page.getByRole("region", { name: "Catalog history", exact: true });
const assignmentHistory = (page: Page) => page.getByRole("region", { name: "Assignment history", exact: true });
const bindingHistory = (page: Page) => page.getByRole("region", { name: "Binding history", exact: true });
const recordPanel = (page: Page) => page.getByRole("region", { name: "Record inspection — synthetic I1 group only", exact: true });
const instantField = (page: Page) => page.getByLabel("Effective instant (UTC) — required", { exact: true });
const catalogSelect = (page: Page) => page.getByLabel("Catalog", { exact: true });
const versionSelect = (page: Page) => page.getByLabel("Version", { exact: true });
const caseSelect = (page: Page) => page.getByLabel("Use case", { exact: true });
const sourceSelect = (page: Page) => page.getByLabel("Source", { exact: true });
const cancelButton = (page: Page) => page.getByRole("button", { name: "Cancel pending request", exact: true });
const reinitialize = (page: Page) => page.getByRole("button", { name: "Reinitialize offline lab", exact: true });
const forbiddenControl = /^(Bind|Assign|Approve|Execute|Publish|Retire|Save|Create|Edit draft|Run synthetic question|Review plan|Sign in|Retry)$/i;
// Fixed browser witnesses requested from Frontend; not imported from the fixture.
// The supplied synthetic history offers dataset 2 at checkpoint 25, while
// current binding is read at checkpoint 40. Compare the exact reference pin,
// recorded checkpoint and separate current-assignment frame, not mode headings.
const fixtureUid = (n: number) => `715a3b46-f4e2-44e1-a983-${n.toString(16).padStart(12, "0")}`;
const baseline = {
  catalog: "quartermaster-supply-chain", mismatchCatalog: "synthetic-procurement",
  version: "0.1.0", useCase: "supply-chain-impact", source: "fixture-evidence",
  generation: fixtureUid(1), catalogUid: fixtureUid(10), releaseUid: fixtureUid(20),
  sourceUid: fixtureUid(3), currentCheckpoint: "40", historicalCheckpoint: "10",
  oldDataset: fixtureUid(51), currentDataset: fixtureUid(52),
  oldSnapshot: fixtureUid(61), currentSnapshot: fixtureUid(62),
  oldDatasetHash: createHash("sha256").update('{"synthetic_dataset":1}').digest("hex"),
  currentDatasetHash: createHash("sha256").update('{"synthetic_dataset":2}').digest("hex"),
};
// Presentation-only data in an admitted payload, not instructions or new modes.
// Frontend's fixed evidence record (checkpoint 35) contains this display witness.
// These values are explicit test expectations, never imported from fixture exports.
const hostileMarkup = '<img src=x onerror="globalThis.__i5Injected=true">OFFLINE-I5-INERT';
const longText = "OFFLINE-I5-TEXT-START:" + "x".repeat(2200) + ":OFFLINE-I5-TEXT-END";
const textFragment1 = [...longText].slice(0, 2000).join("");
const textFragment2 = [...longText].slice(2000).join("");

async function open(page: Page, scenario = "baseline") {
  await page.goto(`/?workspace=offline-i5&scenario=${scenario}`);
  await expect(page.getByText(warning, { exact: true })).toBeVisible();
  await expect(page.getByRole("status")).toContainText(/Offline lab ready|Offline initialization complete/);
}
async function offered(select: Locator) {
  return select.locator("option").evaluateAll(options => options
    .map(option => ({ value: (option as HTMLOptionElement).value,
      disabled: (option as HTMLOptionElement).disabled }))
    .filter(option => option.value !== "" && !option.disabled).map(option => option.value));
}
async function choose(select: Locator, index = 0) {
  await expect.poll(async () => (await offered(select)).length).toBeGreaterThan(index);
  const values = await offered(select);
  await select.selectOption(values[index]);
  return values[index];
}
async function catalog(page: Page) {
  await choose(catalogSelect(page));
  await expect(versionSelect(page)).toHaveValue("");
  return choose(versionSelect(page));
}
async function catalogReady(page: Page) {
  const version = await catalog(page);
  await expect(catalogLane(page)).toContainText("Aggregate/workflow revision");
  return version;
}
async function selectAdmitted(page: Page, select: Locator, value: string, nextPageName: string) {
  // Browse for a specific declared handle, never scan until an action happens
  // to become enabled. Every continuation is an explicit user button action.
  if (!(await offered(select)).includes(value)) {
    // A prior selection may have invalidated this ancestor's cursor. A fresh
    // first page is a separate explicit user action, never an automatic retry.
    await page.getByRole("button", { name: nextPageName.replace(/^Next /, "Read first "), exact: true }).click();
    await expect(page.getByRole("status")).toHaveText("Page replaced. Choose an offered handle explicitly.");
  }
  for (let pageNo = 0; pageNo < 8; pageNo++) {
    if ((await offered(select)).includes(value)) {
      await select.selectOption(value);
      await expect(select).toHaveValue(value);
      return;
    }
    const before = await offered(select);
    await page.getByRole("button", { name: nextPageName, exact: true }).click();
    await expect.poll(async () => JSON.stringify(await offered(select)) !== JSON.stringify(before)).toBe(true);
  }
  throw new Error(`Required synthetic admitted handle was not offered: ${value}`);
}
async function baselineCatalog(page: Page, catalogId = baseline.catalog) {
  await selectAdmitted(page, catalogSelect(page), catalogId, "Next catalog page");
  await selectAdmitted(page, versionSelect(page), baseline.version, "Next version page");
  await expect(catalogLane(page)).toContainText("Aggregate/workflow revision");
}
async function baselineCase(page: Page) {
  await selectAdmitted(page, caseSelect(page), baseline.useCase, "Next use-case page");
  await expect(caseLane(page)).toContainText("Assignment revision");
}
async function controlledValue(page: Page, button: Locator) {
  await expect(button).toHaveAttribute("aria-controls", /.+/);
  const id = await button.getAttribute("aria-controls");
  return page.locator(`[id=${JSON.stringify(id)}]`);
}
async function expandValue(page: Page, parent: Locator, field: string) {
  const button = parent.getByRole("button", { name: `Expand ${field}`, exact: true });
  const value = await controlledValue(page, button);
  await expect(button).toBeEnabled();
  await button.click();
  await expect(parent.getByRole("button", { name: `Collapse ${field}`, exact: true })).toHaveAttribute("aria-expanded", "true");
  await expect(value).toBeVisible();
  return value;
}
async function field(panel: Locator, label: string) {
  const term = panel.locator("dt").filter({ hasText: new RegExp(`^${label}$`, "i") });
  await expect(term).toHaveCount(1);
  return term.locator("+ dd");
}
async function expectField(panel: Locator, label: string, value: string) {
  await expect(await field(panel, label)).toHaveText(value);
}
async function jsonField(panel: Locator, key: string, value: string) {
  const line = panel.getByText(`${key}:`, { exact: true }).locator("..");
  await expect(line).toHaveCount(1);
  await expect(line).toHaveText(`${key}: ${value}`);
}
async function eventAt(page: Page, resource: "Catalog" | "Assignment" | "Binding", checkpoint: string) {
  const history = page.getByRole("region", { name: `${resource} history`, exact: true });
  for (let i = 0; i < 8; i++) {
    const event = history.getByRole("article").filter({ has: page.getByText(checkpoint, { exact: true }) });
    if (await event.count()) {
      await expectField(event, "Recorded checkpoint", checkpoint);
      return event;
    }
    const before = JSON.stringify(await history.getByRole("article").allTextContents());
    await history.getByRole("button", { name: `Next ${resource.toLowerCase()} history page`, exact: true }).click();
    await expect.poll(async () => {
      const after = await history.getByRole("article").allTextContents();
      return after.length > 0 && JSON.stringify(after) !== before;
    }).toBe(true);
  }
  throw new Error("Required synthetic history checkpoint was not offered.");
}
async function readFirstRecordHistory(page: Page) {
  const action = page.getByRole("button", { name: "Inspect record history", exact: true });
  for (let pageNo = 0; pageNo < 8; pageNo++) {
    if (await action.count() > 0) { await action.first().click(); return; }
    const before = JSON.stringify(await catalogHistory(page).getByRole("article").allTextContents());
    await catalogHistory(page).getByRole("button", { name: "Next catalog history page", exact: true }).click();
    await expect.poll(async () => {
      const after = await catalogHistory(page).getByRole("article").allTextContents();
      return after.length > 0 && JSON.stringify(after) !== before;
    }).toBe(true);
  }
  throw new Error("Baseline must offer an explicit tagged record reference.");
}
async function history(page: Page) {
  await catalogReady(page);
  await catalogLane(page).getByRole("button", { name: "History", exact: true }).click();
  await expect(catalogHistory(page)).toContainText("History inspection");
  await expect(catalogHistory(page).getByRole("article").first()).toBeVisible();
}
async function assertNoTargets(page: Page) {
  for (const select of [catalogSelect(page), caseSelect(page), versionSelect(page), sourceSelect(page)]) {
    if (await select.count()) await expect(select).toHaveValue("");
  }
  await expect(page.getByRole("button", { name: "Inspect record", exact: true })).toHaveCount(0);
}
async function noOverflow(page: Page) {
  expect(await page.evaluate(() => ({
    width: window.innerWidth, scroll: document.documentElement.scrollWidth,
  }))).toEqual(expect.objectContaining({ width: expect.any(Number) }));
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
}

test.describe("offline I5 public workspace", () => {
  let forbiddenRequests: string[], consoleMessages: string[], pageErrors: string[];
  function forbidden(request: Request) {
    const url = new URL(request.url());
    return url.origin !== "http://127.0.0.1:8772" ||
      !["GET", "HEAD"].includes(request.method()) ||
      ["fetch", "xhr", "websocket", "eventsource", "ping"].includes(request.resourceType()) ||
      /^\/(?:ontology\/v1|catalogs|catalog-schema|capabilities|use-cases|local-tools|mock-planning)(?:\/|$)/.test(url.pathname);
  }
  test.beforeEach(async ({ page }) => {
    forbiddenRequests = []; consoleMessages = []; pageErrors = [];
    page.on("request", request => {
      if (forbidden(request)) forbiddenRequests.push(`${request.method()} ${request.resourceType()} ${request.url()}`);
      if (request.headers()["authorization"] || request.headers()["x-demo-actor"]) {
        forbiddenRequests.push("credential/mock-actor header");
      }
    });
    page.on("websocket", socket => forbiddenRequests.push(`websocket ${socket.url()}`));
    page.on("console", message => consoleMessages.push(message.text()));
    page.on("pageerror", error => pageErrors.push(error.message));
    // Contain an accidental escape, but still fail for every attempted request.
    await page.route("**/*", route => forbidden(route.request()) ? route.abort("blockedbyclient") : route.continue());
  });
  test.afterEach(async ({ page }) => {
    expect(forbiddenRequests, "I5 permits loopback documents/assets only, never logical or legacy data").toEqual([]);
    expect(pageErrors).toEqual([]);
    expect(consoleMessages.join("\n")).not.toMatch(/Bearer |X-Demo-Actor|next_cursor|PRIVATE-|DO-NOT-EXPOSE/);
    await expect(page.getByRole("button", { name: forbiddenControl })).toHaveCount(0);
  });

  test("explicit initialization offers handles but never selects catalog/version/use case/source or an execution target", async ({ page }) => {
    await open(page);
    await assertNoTargets(page);
    expect((await offered(catalogSelect(page))).length).toBeGreaterThan(0);
    expect((await offered(caseSelect(page))).length).toBeGreaterThan(0);
    await expect(page.getByLabel("Test identity", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("textbox", { name: /token|credential|actor|origin|connection|record.*uid/i })).toHaveCount(0);
    await expect(page.getByRole("link")).toHaveCount(0);
    await expect(page.locator(".react-flow")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await expect(page.getByRole("main")).toHaveCount(1);
    await expect(page.getByRole("status")).toHaveAttribute("aria-live", "polite");
    const details = await expandValue(page, page.getByRole("main"), "Initialization details — fixture declarations");
    await expandValue(page, details, "capabilities");
    await expect(page.getByText("ontology-v1-proposed", { exact: false })).toBeVisible();
    await expect(page.getByText("authenticated-synthetic-proposal", { exact: false })).toBeVisible();
    await expect(page.getByRole("button", { name: "Collapse Initialization details — fixture declarations", exact: true })).toBeVisible();
  });

  test("empty pages remain complete but empty, with no manufactured seed, singleton or sign-in suggestion", async ({ page }) => {
    await open(page, "empty");
    await assertNoTargets(page);
    expect(await offered(catalogSelect(page))).toEqual([]);
    expect(await offered(caseSelect(page))).toEqual([]);
    await expect(page.getByText("No admitted catalogs in this fixture page.", { exact: true })).toBeVisible();
    await expect(page.getByText("No admitted use cases in this fixture page.", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: /^Next .* page$/ })).toHaveCount(0);
    await reinitialize(page).click();
    await expect(page.getByRole("status")).toContainText(/ready|complete/);
    await assertNoTargets(page);
  });

  for (const query of [
    "workspace=unknown", "workspace=offline-i5&workspace=offline-i5",
    "workspace=&workspace=offline-i5", "workspace=offline-i5&scenario=",
    "workspace=offline-i5&scenario=unknown", "workspace=offline-i5&scenario=baseline&scenario=empty",
    "workspace=offline-i5&scenario=%3Cimg%20src=x%20onerror=alert(1)%3E",
  ]) {
    test(`invalid initial-load mode fails closed: ${query}`, async ({ page }) => {
      await page.goto(`/?${query}`);
      const notice = query.startsWith("workspace=unknown") || query.includes("&workspace=")
        ? "Unsupported workspace mode. No workspace was opened."
        : "Unsupported offline fixture scenario. No inspection session was started.";
      await expect(page.getByText(notice, { exact: true })).toBeVisible();
      await expect(catalogSelect(page)).toHaveCount(0);
      await expect(page.getByLabel("Test identity", { exact: true })).toHaveCount(0);
      await expect(page.locator("img, script[src='x']")).toHaveCount(0);
      await expect(reinitialize(page)).toHaveCount(0);
    });
  }

  test("catalog and version require separate actions; current/history/historical/current are fresh deliberate modes", async ({ page }) => {
    await open(page);
    await choose(catalogSelect(page));
    await expect(versionSelect(page)).toHaveValue("");
    await expect(sourceSelect(page)).toHaveValue("");
    await expect(catalogLane(page).getByText("Aggregate/workflow revision", { exact: true })).toHaveCount(0);
    const selected = await choose(versionSelect(page));
    const lane = catalogLane(page);
    await expect(lane).toContainText("Current inspection");
    await expect(lane).toContainText(selected);
    await expect(lane).toContainText("Aggregate/workflow revision");
    await expect(lane).toContainText("Content revision");
    await expect(lane).toContainText("At inspected checkpoint");
    await expect(lane).toContainText("Current state");
    await expect(sourceSelect(page)).toHaveValue("");
    const historyButton = lane.getByRole("button", { name: "History", exact: true });
    await expect(historyButton).toHaveAttribute("aria-pressed", "false");
    await historyButton.click();
    await expect(historyButton).toHaveAttribute("aria-pressed", "true");
    const events = catalogHistory(page);
    await expect(events).toContainText("History inspection");
    await expect(events.getByRole("list")).toBeVisible();
    await expect(events).toContainText("mock-import");
    await expect(events).toContainText("Unknown / not supplied");
    await events.getByRole("button", { name: "Inspect catalog at checkpoint", exact: true }).first().click();
    await expect(lane).toContainText("Historical inspection");
    await expect(lane).toContainText("Recorded checkpoint");
    await lane.getByRole("button", { name: "Current inspection", exact: true }).click();
    await expect(lane).toContainText("Current inspection");
    await expect(lane).not.toContainText("Historical inspection");
    await expect(sourceSelect(page)).toHaveValue("");
  });

  test("source comes only from admitted catalog, and binding needs independent explicit use case and source", async ({ page }) => {
    await open(page);
    await baselineCatalog(page);
    await expect(sourceSelect(page)).toHaveValue("");
    await expect(caseSelect(page)).toHaveValue("");
    const inspect = page.getByRole("button", { name: "Inspect binding", exact: true });
    await expect(inspect).toBeDisabled();
    await sourceSelect(page).selectOption(baseline.source);
    await expect(inspect).toBeDisabled();
    await baselineCase(page);
    await expect(caseLane(page)).toContainText("Assignment revision");
    await expect(inspect).toBeEnabled();
    await inspect.click();
    const bindingPanel = page.getByRole("region", { name: "Source binding", exact: true });
    await expectField(bindingPanel, "Binding revision", "1");
    await expect(bindingPanel.getByRole("heading", { name: "Current binding inspection", exact: true })).toBeVisible();
    await expect(bindingPanel.getByRole("button", { name: "Current inspection", exact: true })).toHaveAttribute("aria-pressed", "true");
    const provenance = await expandValue(page, bindingPanel, "Provenance");
    const target = await expandValue(page, provenance, "target");
    const catalogPin = await expandValue(page, target, "catalog_pin");
    await jsonField(catalogPin, "release_uid", baseline.releaseUid);
    const bound = await expandValue(page, target, "bound_dataset");
    await jsonField(bound, "dataset_uid", baseline.currentDataset);
    await jsonField(bound, "dataset_manifest_hash", baseline.currentDatasetHash);
    await expectField(bindingPanel, "Recorded checkpoint", baseline.currentCheckpoint);
    await expect(caseLane(page)).toContainText("Inspection metadata only");
    await expect(caseLane(page)).toContainText(/Declared source snapshot date|snapshot/i);
    await expect(page.getByRole("button", { name: /Bind source|Assign target|Execute binding/i })).toHaveCount(0);
    // A user picking another catalog may not carry a previously selected source/pin.
    await catalogSelect(page).selectOption("");
    await expect(versionSelect(page)).toHaveValue("");
    await expect(sourceSelect(page)).toHaveValue("");
    await expect(caseLane(page).getByText("Binding revision", { exact: true })).toHaveCount(0);
    await expect(inspect).toBeDisabled();
  });

  test("explicitly mismatched admitted catalog and use case block binding and cannot manufacture dataset authority", async ({ page }) => {
    await open(page);
    await baselineCatalog(page, baseline.mismatchCatalog);
    await baselineCase(page);
    await sourceSelect(page).selectOption(baseline.source);
    await expect(catalogSelect(page)).toHaveValue(baseline.mismatchCatalog);
    await expect(caseSelect(page)).toHaveValue(baseline.useCase);
    await expect(versionSelect(page)).toHaveValue(baseline.version);
    await expect(page.getByText("Inspect the exact catalog release declared by the current assignment before inspecting this source binding.", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Inspect binding", exact: true })).toBeDisabled();
    const bindingPanel = page.getByRole("region", { name: "Source binding", exact: true });
    await expect(bindingPanel.getByText(baseline.currentDataset, { exact: false })).toHaveCount(0);
    await expect(page.getByLabel("Dataset", { exact: true })).toHaveCount(0);
    // Historical target text is not an implicit re-selection or current pin.
    await caseLane(page).getByRole("button", { name: "History", exact: true }).first().click();
    await expect(assignmentHistory(page)).toContainText("History inspection");
    await assignmentHistory(page).getByRole("button", { name: "Inspect assignment at checkpoint", exact: true }).first().click();
    await expect(caseLane(page)).toContainText("Historical assignment inspection");
    await expect(catalogSelect(page)).toHaveValue(baseline.mismatchCatalog);
    await expect(page.getByRole("button", { name: "Inspect binding", exact: true })).toBeDisabled();
    await expect(page.getByLabel("Dataset", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Inspect catalog reference", exact: true, disabled: false })).toHaveCount(0);
    await expect(page.getByText("Reference unavailable for inspection with the currently offered handles.", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Inspect binding reference", exact: true, disabled: false })).toHaveCount(0);
    // Even with a separately offered record/checkpoint/instant, a mismatched
    // catalog and historical reference cannot create an exact dataset choice.
    await caseLane(page).getByRole("button", { name: "History", exact: true }).first().click();
    const recordEvent = await eventAt(page, "Assignment", "25");
    await recordEvent.getByRole("button", { name: "Inspect record history", exact: true }).first().click();
    await choose(page.getByLabel("Record revision / checkpoint", { exact: true }));
    await expect(page.getByRole("radio", { name: "Exact dataset", exact: true })).toBeDisabled();
    await instantField(page).fill("2026-12-01T00:00:00.1234567Z");
    const datasets = page.getByLabel("Dataset", { exact: true });
    expect(await offered(datasets)).toEqual([]);
    await expect(datasets).toHaveValue("");
    await expect(page.getByRole("button", { name: "Inspect record", exact: true })).toBeDisabled();
    await expect(catalogSelect(page)).toHaveValue(baseline.mismatchCatalog);
  });

  test("use-case history references do not select an unoffered catalog/version or assign anything", async ({ page }) => {
    await open(page);
    await choose(caseSelect(page));
    await expect(caseLane(page)).toContainText("Assignment revision");
    await expect(catalogSelect(page)).toHaveValue("");
    await expect(versionSelect(page)).toHaveValue("");
    await expect(page.getByText("Reference unavailable for inspection with the currently offered handles.", { exact: true })).toBeVisible();
    await caseLane(page).getByRole("button", { name: "History", exact: true }).first().click();
    await expect(assignmentHistory(page)).toContainText("History inspection");
    await assignmentHistory(page).getByRole("button", { name: "Inspect assignment at checkpoint", exact: true }).first().click();
    await expect(caseLane(page)).toContainText("Historical assignment inspection");
    await expect(catalogSelect(page)).toHaveValue("");
    await caseLane(page).getByRole("button", { name: "Current inspection", exact: true }).first().click();
    await expect(caseLane(page)).toContainText("Current assignment inspection");
    await expect(catalogSelect(page)).toHaveValue("");
  });

  test("record history comes only from explicit tagged history ref; timeline requires revision, mode and exact UTC instant", async ({ page }) => {
    await open(page);
    await history(page);
    await readFirstRecordHistory(page);
    const revision = page.getByLabel("Record revision / checkpoint", { exact: true });
    const instant = instantField(page);
    const inspect = page.getByRole("button", { name: "Inspect record", exact: true });
    await expect(revision).toHaveValue("");
    await expect(instant).toHaveValue("");
    await expect(page.getByRole("radio", { name: "Timeline", exact: true })).not.toBeChecked();
    await expect(page.getByRole("radio", { name: "Exact dataset", exact: true })).not.toBeChecked();
    await expect(inspect).toBeDisabled();
    await choose(revision);
    await expect(instant).toHaveValue("");
    await expect(inspect).toBeDisabled();
    await page.getByRole("radio", { name: "Timeline", exact: true }).check();
    for (const invalid of ["2026-12-01", "2026-12-01T00:00:00", " 2026-12-01T00:00:00Z",
      "2026-02-30T00:00:00Z", "2026-12-01T00:00:00.12345678Z"]) {
      await instant.fill(invalid); await instant.blur();
      await expect(inspect).toBeDisabled();
      await expect(instant).toHaveValue(invalid); // no trim, rounding or selector repair
      await expect(instant).toHaveAttribute("aria-invalid", "true");
      await expect(page.getByText("Enter a complete UTC instant with Z.", { exact: true })).toBeVisible();
    }
    await instant.fill("2026-12-01T00:00:00.1234567Z");
    await expect(inspect).toBeEnabled();
    await inspect.click();
    await expect(page.getByText("Timeline inspection — no exact dataset selected.", { exact: true })).toBeVisible();
    await expectField(recordPanel(page), "Stored segment number", "1");
    await expect(recordPanel(page)).toContainText("Effective ranges are half-open");
    await expect(page.getByRole("link", { name: /record|input|endpoint/i })).toHaveCount(0);
    await instant.fill("");
    await expect(page.getByText("Timeline inspection — no exact dataset selected.", { exact: true })).toHaveCount(0);
    await expect(inspect).toBeDisabled();
    await expect(page.getByRole("radio", { name: "Exact dataset", exact: true })).toBeDisabled();
    const dataset = page.getByLabel("Dataset", { exact: true });
    await expect(dataset).toHaveValue("");
    await expect(inspect).toBeDisabled();
    await expect(page.getByText("No independently inspected matching dataset reference is available. Timeline inspection still requires an explicit checkpoint and effective instant.", { exact: true })).toBeVisible();
  });

  test("independently inspected execution reference enables explicit dataset record selection, never an inferred manifest", async ({ page }) => {
    await open(page);
    await baselineCatalog(page);
    await sourceSelect(page).selectOption(baseline.source); await baselineCase(page);
    await page.getByRole("button", { name: "Inspect binding", exact: true }).click();
    const bindingPanel = page.getByRole("region", { name: "Source binding", exact: true });
    await expectField(bindingPanel, "Binding revision", "1");
    const currentData = await expandValue(page, bindingPanel, "Provenance");
    const currentTarget = await expandValue(page, currentData, "target");
    const currentPin = await expandValue(page, currentTarget, "catalog_pin");
    const currentBound = await expandValue(page, currentTarget, "bound_dataset");
    await jsonField(currentPin, "release_uid", baseline.releaseUid);
    await jsonField(currentBound, "dataset_uid", baseline.currentDataset);
    await jsonField(currentBound, "dataset_manifest_hash", baseline.currentDatasetHash);
    await expectField(bindingPanel, "Recorded checkpoint", baseline.currentCheckpoint);
    const releaseHash = (await currentPin.getByText("release_hash:", { exact: true }).locator("..").innerText()).replace(/^release_hash:\s*/, "");
    expect(releaseHash).toMatch(/^[a-f0-9]{64}$/);
    await bindingPanel.getByRole("button", { name: "History", exact: true }).click();
    const reference = await eventAt(page, "Binding", "25");
    const referenceData = await expandValue(page, reference, "New target reference details");
    const referencePin = await expandValue(page, referenceData, "pin");
    const referenceCatalog = await expandValue(page, referencePin, "catalog_pin");
    const referenceBound = await expandValue(page, referencePin, "bound_dataset");
    await jsonField(referenceCatalog, "release_uid", baseline.releaseUid);
    await jsonField(referenceCatalog, "release_hash", releaseHash);
    await jsonField(referenceBound, "dataset_uid", baseline.currentDataset);
    await jsonField(referenceBound, "dataset_manifest_hash", baseline.currentDatasetHash);
    await reference.getByRole("button", { name: "Inspect binding reference", exact: true }).click();
    await expect(bindingPanel).toContainText("Historical binding inspection");
    await expect(bindingPanel.getByRole("button", { name: "Current inspection", exact: true })).toHaveAttribute("aria-pressed", "false");
    await expectField(bindingPanel, "Store generation", baseline.generation);
    await expectField(bindingPanel, "Recorded checkpoint", "25");
    const historicalData = await expandValue(page, bindingPanel, "Provenance");
    const historicalTarget = await expandValue(page, historicalData, "target");
    const historicalPin = await expandValue(page, historicalTarget, "catalog_pin");
    const historicalBound = await expandValue(page, historicalTarget, "bound_dataset");
    await jsonField(historicalPin, "catalog_uid", baseline.catalogUid);
    await jsonField(historicalPin, "release_uid", baseline.releaseUid);
    await jsonField(historicalPin, "release_hash", releaseHash);
    await jsonField(historicalBound, "dataset_uid", baseline.currentDataset);
    await jsonField(historicalBound, "dataset_manifest_hash", baseline.currentDatasetHash);
    await jsonField(historicalBound, "snapshot_uid", baseline.currentSnapshot);
    // Regression: a checkpoint assignment read inside a binding chain must not
    // masquerade as the current assignment merely because global mode is binding.
    await expect(caseLane(page).getByRole("heading", { name: "Historical assignment inspection", exact: true })).toBeVisible();
    await expect(caseLane(page).getByRole("heading", { name: "Current assignment inspection", exact: true })).toHaveCount(0);
    // No implicit current replacement and no implicit dataset/record selector.
    await expect(page.getByLabel("Dataset", { exact: true })).toHaveCount(0);
    await expect(caseSelect(page)).toHaveValue(baseline.useCase);
    await expect(catalogSelect(page)).toHaveValue(baseline.catalog);
    await bindingPanel.getByRole("button", { name: "History", exact: true }).click();
    const recordEvent = await eventAt(page, "Binding", "30");
    await recordEvent.getByRole("button", { name: "Inspect record history", exact: true }).click();
    const revisions = page.getByLabel("Record revision / checkpoint", { exact: true });
    const oldRevision = revisions.getByRole("option", { name: /Revision 2 \/ checkpoint 25/ });
    await expect(oldRevision).toHaveCount(1);
    const revisionValue = await oldRevision.getAttribute("value");
    expect(revisionValue).toBeTruthy();
    await revisions.selectOption(revisionValue!);
    await page.getByRole("radio", { name: "Exact dataset", exact: true }).check();
    const dataset = page.getByLabel("Dataset", { exact: true });
    await expect(dataset).toHaveValue("");
    const oldDataset = dataset.getByRole("option", { name: new RegExp(baseline.currentDataset) });
    await expect(oldDataset).toHaveCount(1);
    await expect(oldDataset).toContainText(baseline.currentDatasetHash);
    const datasetValue = await oldDataset.getAttribute("value");
    expect(datasetValue).toBeTruthy();
    await dataset.selectOption(datasetValue!);
    const instant = instantField(page);
    await expect(instant).toHaveValue("");
    await expect(page.getByRole("button", { name: "Inspect record", exact: true })).toBeDisabled();
    await instant.fill("2026-12-01T00:00:00.1234567Z");
    await page.getByRole("button", { name: "Inspect record", exact: true }).click();
    const records = recordPanel(page);
    await expectField(records, "Store generation", baseline.generation);
    await expectField(records, "Recorded checkpoint", "25");
    await expectField(records, "Record revision", "2");
    await expectField(records, "Stored segment number", "1");
    await expectField(records, "Selected effective instant", "2026-12-01T00:00:00.1234567Z");
    const recordData = await expandValue(page, records, "Provenance");
    const selectedRelease = await expandValue(page, recordData, "release");
    await jsonField(selectedRelease, "release_uid", baseline.releaseUid);
    await jsonField(selectedRelease, "release_hash", releaseHash);
    const selectedDataset = await expandValue(page, recordData, "selected_dataset");
    await jsonField(selectedDataset, "dataset_uid", baseline.currentDataset);
    await jsonField(selectedDataset, "dataset_manifest_hash", baseline.currentDatasetHash);
    await jsonField(selectedDataset, "snapshot_uid", baseline.currentSnapshot);
    await jsonField(selectedDataset, "source_uid", baseline.sourceUid);
    await page.getByRole("radio", { name: "Timeline", exact: true }).check();
    await expect(dataset).toHaveValue("");
    await expect(dataset).toBeDisabled();
    await expect(records.getByText(baseline.currentDataset, { exact: true })).toHaveCount(0);
    // Returning to current is an explicit new chain. The inspected old reference
    // must not become the current binding just because its historical read worked.
    await bindingPanel.getByRole("button", { name: "Current inspection", exact: true }).click();
    await expectField(bindingPanel, "Recorded checkpoint", baseline.currentCheckpoint);
    await expect(bindingPanel.getByRole("heading", { name: "Current binding inspection", exact: true })).toBeVisible();
    await expect(bindingPanel.getByRole("button", { name: "Current inspection", exact: true })).toHaveAttribute("aria-pressed", "true");
    const freshData = await expandValue(page, bindingPanel, "Provenance");
    const freshTarget = await expandValue(page, freshData, "target");
    const freshDataset = await expandValue(page, freshTarget, "bound_dataset");
    await jsonField(freshDataset, "dataset_uid", baseline.currentDataset);
    await jsonField(freshDataset, "dataset_manifest_hash", baseline.currentDatasetHash);
    await jsonField(freshDataset, "snapshot_uid", baseline.currentSnapshot);
    await expect(catalogSelect(page)).toHaveValue(baseline.catalog);
    await expect(caseSelect(page)).toHaveValue(baseline.useCase);
  });

  test("gaps preserve mock origin, null actor/content, inspection-only retired states, and lawful unavailable detail", async ({ page }) => {
    await open(page, "gaps");
    await history(page);
    const lane = catalogHistory(page);
    await expect(lane).toContainText(/baseline-only|partial/);
    await expect(lane).toContainText("Gap: baseline-only");
    await expect(lane).toContainText("Unknown / not supplied");
    await expect(lane).toContainText("mock-import");
    await expect(lane).toContainText(/inspection only|inspection-only/i);
    await expect(lane).not.toContainText(/Nothing ever happened|authenticated original|verified no.match/i);
    await readFirstRecordHistory(page);
    await choose(page.getByLabel("Record revision / checkpoint", { exact: true }));
    await page.getByRole("radio", { name: "Timeline", exact: true }).check();
    await instantField(page).fill("2026-12-01T00:00:00Z");
    await page.getByRole("button", { name: "Inspect record", exact: true }).click();
    await expect(page.getByRole("alert")).toContainText("History or effective state unavailable.");
    await expect(page.getByText(/redacted|disposed|unavailable/).first()).toBeVisible();
    await expect(page.getByRole("button", { name: "Expand Payload", exact: true })).toHaveCount(0);
    await expect(page.getByText(warning, { exact: true })).toBeVisible();
  });

  for (const [scenario, heading] of [
    ["denied", "Inspection denied."],
    ["malformed", "Invalid fixture response. No inspection data is shown."],
  ]) {
    test(`${scenario}: clear old content/handles, fixed safe failure, explicit recovery only`, async ({ page }) => {
      await open(page, scenario);
      await catalog(page);
      await expect(page.getByRole("alert")).toContainText(heading);
      if (await sourceSelect(page).count()) await expect(sourceSelect(page)).toHaveValue("");
      await expect(page.getByRole("combobox", { name: "Source", exact: true, disabled: false })).toHaveCount(0);
      await expect(catalogLane(page).getByText("Aggregate/workflow revision", { exact: true })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Inspect binding", exact: true, disabled: false })).toHaveCount(0);
      await expect(page.getByRole("button", { name: /^Retry$/i })).toHaveCount(0);
      await expect(page.getByText(/SyntaxError|JSON.parse|Traceback|stack trace/i)).toHaveCount(0);
      await expect(page.getByText(warning, { exact: true })).toBeVisible();
      await reinitialize(page).click();
      await expect(page.getByRole("status")).toContainText(/ready|complete/);
      await assertNoTargets(page);
    });
  }

  test("continuation replaces one history page, never appends or discloses cursors", async ({ page }) => {
    await open(page); await history(page);
    const lane = catalogHistory(page);
    const list = lane.getByRole("list");
    const before = await list.getByRole("article").allTextContents();
    expect(before.length).toBeGreaterThan(0);
    await lane.getByRole("button", { name: "Next catalog history page", exact: true }).click();
    await expect(list).not.toHaveText(before.join(""));
    await expect(list.getByRole("article").first()).toBeVisible();
    const after = await list.getByRole("article").allTextContents();
    expect(after.length).toBeGreaterThan(0);
    for (const text of before) expect(after).not.toContain(text);
    expect(after.length).toBeLessThanOrEqual(50);
    expect(page.url()).not.toMatch(/cursor|checkpoint|dataset/);
    expect(await page.locator("body").innerHTML()).not.toMatch(/next_cursor|data-cursor|cursor=/);
    expect(consoleMessages.join("\n")).not.toMatch(/cursor/i);
  });

  for (const [scenario, heading] of [
    ["cursor-stale", "History or page continuation is stale."],
    ["generation-change", "Fixture generation changed. Reinitialize to inspect again."],
  ]) {
    test(`${scenario}: page failure removes stale history and does not restart`, async ({ page }) => {
      await open(page, scenario); await history(page);
      const lane = catalogHistory(page);
      await lane.getByRole("button", { name: "Next catalog history page", exact: true }).click();
      await expect(page.getByRole("alert")).toContainText(heading);
      await expect(lane.getByRole("article")).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Inspect record history", exact: true })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Next catalog history page", exact: true })).toHaveCount(0);
      if (scenario === "generation-change") {
        await assertNoTargets(page);
        await expect(page.getByRole("combobox", { name: "Catalog", exact: true, disabled: false })).toHaveCount(0);
        await reinitialize(page).click();
        await expect(page.getByRole("status")).toContainText(/ready|complete/);
        await assertNoTargets(page);
      } else {
        await lane.getByRole("button", { name: "Read first catalog history page", exact: true }).click();
        await expect(lane).toContainText("History inspection");
        await expect(lane.getByRole("article").first()).toBeVisible();
      }
    });
  }

  for (const scenario of ["cancel-late", "denied-late"]) {
    test(`${scenario}: keyboard cancel hides context before late buffer, recovers focus, no stale denial`, async ({ page }) => {
      await open(page, scenario);
      await choose(catalogSelect(page)); await choose(versionSelect(page));
      await expect(cancelButton(page)).toBeVisible();
      await expect(reinitialize(page)).toBeDisabled();
      await expect(catalogLane(page).locator('[aria-busy="true"]')).toHaveCount(1);
      await cancelButton(page).focus();
      await page.keyboard.press("Enter");
      await expect(page.getByRole("status")).toContainText("Request cancelled. No previous result is shown.");
      await expect(catalogLane(page).getByText("Aggregate/workflow revision", { exact: true })).toHaveCount(0);
      await expect(sourceSelect(page)).toHaveValue("");
      await expect(cancelButton(page)).toHaveCount(0);
      await expect.poll(() => page.evaluate(() => document.activeElement !== document.body)).toBe(true);
      await expect(page.getByRole("alert")).toHaveCount(0);
      // Re-read is deliberate; the first scenario-held response is already obsolete.
      await catalogLane(page).getByRole("button", { name: "Current inspection", exact: true }).click();
      await expect(catalogLane(page)).toContainText("Aggregate/workflow revision");
      await expect(page.getByRole("alert")).toHaveCount(0);
      await expect(catalogLane(page).locator('[aria-busy="true"]')).toHaveCount(0);
    });
  }

  test("context edit clears old provenance, source, expansion and record selectors synchronously", async ({ page }) => {
    await open(page); await catalogReady(page);
    const expand = catalogLane(page).getByRole("button", { name: "Expand Catalog document", exact: true });
    await expand.click();
    await expect(expand).toHaveCount(0);
    await choose(sourceSelect(page));
    await catalogSelect(page).focus();
    await catalogSelect(page).selectOption("");
    // Evaluate immediately after the user transition, not after a replacement response.
    expect(await versionSelect(page).inputValue()).toBe("");
    expect(await sourceSelect(page).inputValue()).toBe("");
    await expect(catalogLane(page).getByRole("button", { name: "Collapse Catalog document", exact: true })).toHaveCount(0);
    await expect(catalogLane(page).getByText("Aggregate/workflow revision", { exact: true })).toHaveCount(0);
    await expect(instantField(page)).toHaveCount(0);
    await expect(catalogSelect(page)).toBeFocused();
  });

  test("keyboard native selections and disclosures retain focus, controlled state and no modal trap", async ({ page }) => {
    await open(page);
    const select = catalogSelect(page);
    await select.focus(); await page.keyboard.press("ArrowDown"); await page.keyboard.press("Enter");
    await expect(select).not.toHaveValue("");
    await expect(versionSelect(page)).toHaveValue("");
    await versionSelect(page).focus(); await page.keyboard.press("ArrowDown"); await page.keyboard.press("Enter");
    await expect(catalogLane(page)).toContainText("Aggregate/workflow revision");
    const expand = catalogLane(page).getByRole("button", { name: "Expand Catalog document", exact: true });
    await expand.focus(); await page.keyboard.press("Enter");
    const collapse = catalogLane(page).getByRole("button", { name: "Collapse Catalog document", exact: true });
    await expect(collapse).toHaveAttribute("aria-expanded", "true");
    await expect(collapse).toHaveAttribute("aria-controls", /.+/);
    await collapse.focus(); await page.keyboard.press("Enter");
    await expect(expand).toBeFocused();
    await expect(expand).toHaveAttribute("aria-expanded", "false");
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement?.tagName)).not.toBe("BODY");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.locator('[tabindex]:not([tabindex="0"]):not([tabindex="-1"])')).toHaveCount(0);
  });

  test("untrusted JSON is bounded inert text; local windows and fragments do not expose hidden DOM dumps", async ({ page }) => {
    const dialogs: string[] = [];
    page.on("dialog", async dialog => { dialogs.push(dialog.message()); await dialog.dismiss(); });
    await open(page); await history(page);
    const evidence = await eventAt(page, "Catalog", "35");
    await evidence.getByRole("button", { name: "Inspect record history", exact: true }).click();
    await page.getByLabel("Record revision / checkpoint", { exact: true }).selectOption({ label: "Revision 2 / checkpoint 25" });
    await page.getByRole("radio", { name: "Timeline", exact: true }).check();
    await instantField(page).fill("2026-12-01T00:00:00.1234567Z");
    await page.getByRole("button", { name: "Inspect record", exact: true }).click();
    const panel = recordPanel(page);
    const payloadButton = panel.getByRole("button", { name: "Expand Payload", exact: true });
    await expect(payloadButton).toHaveAttribute("aria-expanded", "false");
    await expect(panel.getByText(hostileMarkup, { exact: false })).toHaveCount(0);
    const payload = await expandValue(page, panel, "Payload");
    const witness = await expandValue(page, payload, "display-window-example");
    await expect(witness.getByText(hostileMarkup, { exact: false })).toHaveCount(1);
    await expect(witness.getByText(hostileMarkup, { exact: false })).toBeVisible();
    await expect(panel).toContainText("Display window — local clipping, not a history gap.");
    await expect(page.locator("main img, main iframe, main object, main embed, main svg script")).toHaveCount(0);
    await expect(page.locator("main script")).toHaveCount(0);
    await expect(page.getByRole("link", { name: /javascript:|https?:|endpoint|input/i })).toHaveCount(0);
    expect(dialogs).toEqual([]);
    expect(await page.evaluate(() => (globalThis as typeof globalThis & { __i5Injected?: boolean }).__i5Injected)).toBeUndefined();

    // Exactly 105 supplied members: the first 100 are replaced by the final five.
    const markers = async (container: Locator, pattern: RegExp) => {
      const visible = (await container.locator(".i5-json-scalar:visible").allTextContents()).join("\n").match(pattern) ?? [];
      const inDom = (await container.locator(".i5-json-scalar").allTextContents()).join("\n").match(pattern) ?? [];
      expect(inDom).toEqual(visible); // no hidden full-value DOM dump
      expect(new Set(visible).size).toBe(visible.length);
      return visible;
    };
    const members = await expandValue(page, witness, "members");
    expect(await markers(members, /member-\d{3}:/g)).toEqual(
      Array.from({ length: 100 }, (_, i) => `member-${String(i).padStart(3, "0")}:`),
    );
    const nextMembers = members.getByRole("button", { name: "Next members", exact: true });
    await expect(nextMembers).toBeEnabled();
    await nextMembers.focus(); await page.keyboard.press("Enter");
    expect(await markers(members, /member-\d{3}:/g)).toEqual(
      Array.from({ length: 5 }, (_, i) => `member-${100 + i}:`),
    );
    await expect(members.getByText("member-000:", { exact: true })).toHaveCount(0);
    await witness.getByRole("button", { name: "Collapse members", exact: true }).click();

    // Fixed long scalar: actual fragment-control actions must replace text,
    // with no hidden full scalar and a 2000-code-point bound on each window.
    const longRow = witness.getByText("long-text:", { exact: true }).locator("..");
    const nextText = longRow.getByRole("button", { name: "Next text fragment", exact: true });
    await expect(nextText).toHaveCount(1);
    const text = longRow.locator(":scope > span").first();
    await expect(text).toHaveText(textFragment1);
    expect([...(await text.innerText())].length).toBeLessThanOrEqual(2000);
    await nextText.click();
    await expect(text).toHaveText(textFragment2);
    expect([...(await text.innerText())].length).toBeLessThanOrEqual(2000);
    expect((await witness.innerText()).includes(textFragment1)).toBe(false);
    await nextText.click();
    await expect(text).toHaveText(textFragment1);
    expect((await witness.textContent())!.includes(textFragment2)).toBe(false);

    // Twelve offered groups of 100 distinct scalars exercise the *shared*
    // 1000-row budget, rather than a loop that can stop before expanding any.
    const groups = await expandValue(page, witness, "scalar-groups");
    const names = Array.from({ length: 12 }, (_, i) => String(i));
    for (const name of names) {
      await expect(groups.getByRole("button", { name: `Expand ${name}`, exact: true })).toHaveCount(1);
    }
    let expanded = 0, firstBlocked: string | undefined;
    for (const name of names) {
      const button = groups.getByRole("button", { name: `Expand ${name}`, exact: true });
      if (await button.isEnabled()) {
        await button.focus(); await page.keyboard.press("Enter"); expanded++;
      } else {
        await expect(button).toBeDisabled();
        firstBlocked ??= name;
      }
      const rows = await markers(payload, /scalar-\d{1,2}-\d{1,2}\b/g);
      expect(rows.length).toBeLessThanOrEqual(1000);
      expect(await payload.locator(".i5-json-scalar:visible").count()).toBeLessThanOrEqual(1000);
    }
    expect(expanded).toBeGreaterThanOrEqual(9);
    expect(expanded).toBeLessThanOrEqual(10);
    expect(firstBlocked).toBeDefined();
    const before = await markers(payload, /scalar-\d{1,2}-\d{1,2}\b/g);
    expect(before.length).toBeGreaterThanOrEqual(900);
    expect(await payload.locator(".i5-json-scalar:visible").count()).toBe(1000);
    await expect(payload.getByText("Display window limit reached. Collapse another section to expand.", { exact: true }).first()).toBeVisible();
    await groups.getByRole("button", { name: "Collapse 0", exact: true }).click();
    const recovered = groups.getByRole("button", { name: `Expand ${firstBlocked}`, exact: true });
    await expect(recovered).toBeEnabled(); await recovered.click();
    const after = await markers(payload, /scalar-\d{1,2}-\d{1,2}\b/g);
    expect(after.length).toBe(before.length);
    expect(after).toContain(`scalar-${firstBlocked}-0`);
    expect(after).not.toContain("scalar-0-0");
    expect(await payload.locator(".i5-json-scalar:visible").count()).toBe(1000);
    expect(dialogs).toEqual([]);
    await expect(page.locator("main img, main script, main iframe")).toHaveCount(0);
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

  test("record result is staged until offered reference revision checks finish; mismatch exposes no partial data", async ({ page }) => {
    await open(page); await history(page);
    const event = await eventAt(page, "Catalog", "25");
    const details = await expandValue(page, event, "Prior target reference details");
    await jsonField(details, "record_revision", "1");
    await event.getByRole("button", { name: "Inspect record history", exact: true }).click();
    // Revision 2 is independently offered, but it does not satisfy this exact
    // reference's revision-1 constraint. A successful transport is not enough.
    await page.getByLabel("Record revision / checkpoint", { exact: true }).selectOption({ label: "Revision 2 / checkpoint 25" });
    await page.getByRole("radio", { name: "Timeline", exact: true }).check();
    await instantField(page).fill("2026-12-01T00:00:00.0000001Z");
    await page.getByRole("button", { name: "Inspect record", exact: true }).click();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Read-only record inspection", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Expand Payload", exact: true })).toHaveCount(0);
    await expect(page.getByText("Timeline inspection — no exact dataset selected.", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Inspect binding", exact: true, disabled: false })).toHaveCount(0);
    await expect(page.getByLabel("Dataset", { exact: true })).toHaveCount(0);
  });

  test("removed historical action moves focus to Cancel while pending and a stable survivor after DOM commit", async ({ page }) => {
    await open(page); await history(page);
    const action = catalogHistory(page).getByRole("button", { name: "Inspect catalog at checkpoint", exact: true }).first();
    await action.focus();
    await page.clock.install({ time: new Date("2026-12-01T00:00:00Z") });
    await page.clock.pauseAt(new Date("2026-12-01T00:00:01Z"));
    await page.keyboard.press("Enter");
    await expect(cancelButton(page)).toBeFocused();
    await expect(catalogHistory(page).getByRole("article")).toHaveCount(0);
    await page.clock.runFor(5);
    await expect(catalogLane(page)).toContainText("Historical inspection");
    await expect(cancelButton(page)).toHaveCount(0);
    await expect.poll(() => page.evaluate(() => {
      const active = document.activeElement;
      return active !== document.body && !!active?.isConnected;
    })).toBe(true);
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });

  for (const width of [320, 390, 700, 1150]) {
    test(`responsive ${width}px: long identifiers wrap and controls remain keyboard reachable`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await open(page); await catalogReady(page);
      await noOverflow(page);
      await catalogLane(page).getByRole("button", { name: "History", exact: true }).click();
      await expect(catalogHistory(page)).toContainText("History inspection");
      // The history shell appears before its read completes. Test keyboard
      // reachability only after the completed page makes this control usable;
      // pending focus/Cancel behavior is asserted separately above.
      await expect(catalogHistory(page).getByRole("article").first()).toBeVisible();
      await expect(cancelButton(page)).toHaveCount(0);
      await expect(reinitialize(page)).toBeEnabled();
      await noOverflow(page);
      await reinitialize(page).focus();
      await page.keyboard.press("Tab"); await page.keyboard.press("Shift+Tab");
      await expect(reinitialize(page)).toBeFocused();
      const outline = await reinitialize(page).evaluate(el => {
        const style = getComputedStyle(el);
        return { width: parseFloat(style.outlineWidth), style: style.outlineStyle };
      });
      expect(outline.width).toBeGreaterThanOrEqual(3);
      expect(outline.style).not.toBe("none");
      await expect(reinitialize(page)).toBeInViewport();
    });
  }

  test("reinitialize and new document unload discard all previous selectors, data and pending fixture buffers", async ({ page }) => {
    await open(page, "cancel-late");
    await catalog(page); await expect(cancelButton(page)).toBeVisible();
    // Initial-load entry, not an in-app bridge. Pending old result is disposed on unload.
    await page.goto("/?workspace=offline-i5&scenario=empty");
    await expect(page.getByRole("status")).toContainText(/ready|complete/);
    await assertNoTargets(page);
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(page.getByText("No admitted catalogs in this fixture page.", { exact: true })).toBeVisible();
    expect(await page.evaluate(() => ({
      local: Object.keys(localStorage), session: Object.keys(sessionStorage),
    }))).toEqual({ local: [], session: [] });
    await page.goto("/?workspace=offline-i5");
    await expect(page.getByRole("status")).toContainText(/ready|complete/);
    await catalogReady(page); await choose(caseSelect(page));
    await reinitialize(page).click();
    await expect(page.getByRole("status")).toContainText(/ready|complete/);
    await assertNoTargets(page);
    await expect(catalogLane(page).getByText("Aggregate/workflow revision", { exact: true })).toHaveCount(0);
  });
});

test.describe("legacy entry remains isolated from I5", () => {
  for (const entry of ["/?scenario=malformed", "/?workspace=&scenario=denied"]) {
    test(`${entry} retains mock actor and original default selection, never fixtures`, async ({ page }) => {
      const actors: string[] = [];
      page.on("request", request => {
        const actor = request.headers()["x-demo-actor"]; if (actor) actors.push(actor);
      });
      // Other retained legacy suites create versions in this same temporary
      // server. Compare with the ordinary root under that exact admitted state,
      // rather than falsely requiring a singleton default after those writes.
      await page.goto("/");
      await expect.poll(async () => (await offered(page.getByLabel("Version", { exact: true }))).length).toBeGreaterThan(0);
      const defaultVersion = await page.getByLabel("Version", { exact: true }).inputValue();
      const defaultOptions = await offered(page.getByLabel("Version", { exact: true }));
      actors.length = 0;
      await page.goto(entry);
      await expect(page.getByLabel("Test identity", { exact: true })).toHaveValue("demo-editor");
      await expect.poll(() => offered(page.getByLabel("Version", { exact: true }))).toEqual(defaultOptions);
      await expect(page.getByLabel("Version", { exact: true })).toHaveValue(defaultVersion);
      await page.getByLabel("Version", { exact: true }).selectOption("0.1.0");
      await expect(page.getByTestId("workflow-state")).toHaveText("draft");
      await expect(page.getByText(warning, { exact: true })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Use-case assignments", exact: true })).toBeVisible();
      expect(actors).toContain("demo-editor");
      await expect(page.getByRole("link", { name: /offline|I5/i })).toHaveCount(0);
    });
  }
});
