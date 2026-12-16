import type { Page } from "@playwright/test";
import { test, expect, api, catalogId, config, head, original, useCase, version } from "./fixture";
import type { PilotFixture } from "./fixture";
import { SYNTHETIC_TOKEN } from "./msal.fixture";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const editor = (page: Page) => page.getByRole("form", { name: "Draft editor" });
async function enter(page: Page) { await page.goto("/"); }
async function signIn(page: Page) {
  await enter(page);
  await button(page, "Sign in with Government Entra").click();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeEnabled();
}
async function browse(page: Page) {
  await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await expect(button(page, "Refresh")).toBeEnabled();
  await expect(page.getByRole("heading", { name: original.name, exact: true })).toBeVisible();
}
async function edit(page: Page) {
  await button(page, "Edit draft").click();
  await expect(editor(page)).toBeVisible();
}
async function noStoredSecrets(page: Page) {
  const storage = await page.evaluate(async () => ({
    local: { ...localStorage }, session: { ...sessionStorage },
    databases: (await indexedDB.databases()).map(database => database.name),
  }));
  expect(JSON.stringify(storage)).not.toContain(SYNTHETIC_TOKEN);
  expect(JSON.stringify(storage)).not.toContain("Unconfirmed synthetic edit");
  expect(storage.databases).toEqual([]);
}
async function openAssignments(page: Page) {
  await button(page, "Use-case assignments").click();
  await page.getByLabel("Use case", { exact: true }).selectOption(useCase);
  await expect(button(page, "Reload assignment")).toBeEnabled();
}
const callPaths = (pilot: PilotFixture) => pilot.calls.map(call => `${call.method} ${call.path}`);

test.afterEach(async ({ page, pilot }, info) => {
  if (info.status !== info.expectedStatus) {
    console.log("Synthetic pilot failure diagnostics:", JSON.stringify({
      status: await page.getByRole("status").allTextContents(),
      alerts: await page.getByRole("alert").allTextContents(),
      workflow: await page.getByRole("region", { name: "Release workflow", exact: true }).allTextContents(),
      requests: callPaths(pilot),
      fixtureHeadState: pilot.records.get(head)?.state,
      focus: await page.evaluate(() => document.activeElement?.outerHTML.slice(0, 300)),
    }));
  }
});

test("signed-out gate uses Government memory-only MSAL, serial bootstrap, and explicit empty selections", async ({ page, pilot }) => {
  await enter(page);
  await expect(page.getByText("Synthetic cloud pilot — not qualified governed authority.", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
  expect(callPaths(pilot)).toEqual(["GET /web-config"]);
  await button(page, "Sign in with Government Entra").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Catalog", { exact: true })).toBeEnabled();
  expect(callPaths(pilot)).toEqual([
    "GET /web-config", "GET /capabilities", "GET /catalog-schema", "GET /catalogs", "GET /use-cases",
  ]);
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Test identity", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /execute|ask question|discover sources|plan/i })).toHaveCount(0);
  const msal = await page.evaluate(() => (window as any).__msalCalls);
  expect(msal.find((call: any) => call.operation === "construct").config).toMatchObject({
    auth: { clientId: config.client_id, authority: config.authority, redirectUri: config.redirect_uri },
    cache: { cacheLocation: "memoryStorage" },
  });
  expect(msal.find((call: any) => call.operation === "login").options.scopes).toEqual([config.api_scope]);
  await noStoredSecrets(page);
});

for (const fault of ["commercial-authority", "wrong-mode", "request-id"] as const) {
  test(`public bootstrap fails closed for ${fault}, without identity or protected requests`, async ({ page, pilot }) => {
    if (fault === "commercial-authority") pilot.config.authority =
      `https://login.microsoftonline.com/${config.tenant_id}`;
    else pilot.once("GET", "/web-config", { data: config, corrupt: fault === "wrong-mode" ? "mode" : "request-id" });
    await enter(page);
    await expect(page.getByRole("region", { name: "Government Entra session", exact: true }))
      .toContainText("sign-in configuration could not be loaded");
    await expect(page.getByRole("alert")).toContainText("sign-in-configuration-unavailable");
    await expect(button(page, "Sign in with Government Entra")).toHaveCount(0);
    await expect(button(page, "Reload configuration")).toBeEnabled();
    expect(callPaths(pilot)).toEqual(["GET /web-config"]);
    expect(await page.evaluate(() => (window as any).__msalCalls ?? [])).toEqual([]);
  });
}

test("an MSAL account without an API token never initializes admitted content", async ({ page, pilot }) => {
  await page.addInitScript(() => { (window as any).__accountOnly = true; });
  await enter(page);
  await button(page, "Sign in with Government Entra").click();
  await expect(page.getByRole("status")).toHaveText("Sign-in was not completed.");
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
  expect(callPaths(pilot)).toEqual(["GET /web-config"]);
});

test("copy sends metadata only; full-document save preserves definitions and survives a new page session", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await button(page, "New draft version").click();
  await editor(page).getByLabel("New catalog version", { exact: true }).fill("0.2.0");
  await editor(page).getByLabel("Change summary", { exact: true }).fill("Synthetic browser copy.");
  await editor(page).getByRole("button", { name: "Create draft", exact: true }).click();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("0.2.0");
  expect(pilot.writes()[0]).toMatchObject({ method: "POST", path: `/catalogs/${catalogId}/versions`,
    body: { source_catalog_id: catalogId, source_version: version, expected_source_revision: 1,
      catalog_version: "0.2.0", change_summary: "Synthetic browser copy." } });
  expect(Object.keys(pilot.writes()[0].body).sort()).toEqual([
    "catalog_version", "change_summary", "description", "expected_source_revision", "name",
    "source_catalog_id", "source_version",
  ]);
  await edit(page);
  await editor(page).getByLabel("Catalog description", { exact: true }).fill("Saved synthetic description.");
  await editor(page).getByLabel("Change summary", { exact: true }).fill("Clarify synthetic definitions.");
  await editor(page).getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(editor(page)).toHaveCount(0);
  const saved = pilot.writes()[1];
  expect(saved).toMatchObject({ method: "PUT", path: `/catalogs/${catalogId}/versions/0.2.0`,
    body: { expected_revision: 1, catalog: { description: "Saved synthetic description.",
      governance: { status: "draft", reviewed_by: null, reviewed_at: null, published_at: null } } } });
  expect(saved.body.catalog.entity_types).toEqual(original.entity_types);
  expect(saved.body.catalog.relationship_types).toEqual(original.relationship_types);
  expect(saved.body.catalog.sources).toEqual(original.sources);
  await expect(page.getByRole("status")).toContainText(/revision 2/i);
  await expect(page.getByRole("status")).toContainText("Validation and review cleared");
  await page.reload();
  await button(page, "Sign in with Government Entra").click();
  await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
  await page.getByLabel("Version", { exact: true }).selectOption("0.2.0");
  await expect(page.getByText("Saved synthetic description.", { exact: true })).toBeVisible();
  expect(pilot.writes()).toHaveLength(2);
  await noStoredSecrets(page);
});

test("stale draft preserves edits and its captured revision until explicit confirmed discard", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await edit(page);
  const field = editor(page).getByLabel("Catalog name", { exact: true });
  await field.fill("Unconfirmed synthetic edit");
  // A competing actor's committed state; never injected into the conflict body.
  pilot.setHead("draft", 2).catalog.name = "Other synthetic edit";
  await editor(page).getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("alert"), "One actionable conflict announcement, not duplicate alerts").toHaveCount(1);
  await expect(page.getByRole("alert")).toContainText("Your edits are preserved");
  await expect(field).toHaveValue("Unconfirmed synthetic edit");
  await expect(button(page, "Save draft")).toBeDisabled();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  expect(pilot.writes()).toHaveLength(1);
  expect(pilot.writes()[0].body.expected_revision).toBe(1);
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Discard edits and reload").click();
  await expect(field).toHaveValue("Unconfirmed synthetic edit");
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Discard edits and reload").click();
  await expect(editor(page)).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Other synthetic edit", exact: true })).toBeVisible();
  expect(pilot.writes()).toHaveLength(1);
  expect(pilot.calls.filter(call => call.method === "GET" && call.path === head)).toHaveLength(2);
});

test("lost save response locks mutations until head AND history reads and human reconciliation", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await edit(page);
  await editor(page).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
  pilot.once("PUT", head, { abort: true });
  await button(page, "Save draft").click();
  await expect(page.getByRole("alert")).toContainText("Outcome unknown");
  await expect(page.getByRole("alert")).toContainText("may have committed");
  await expect(button(page, "Save draft")).toBeDisabled();
  await expect(button(page, "Validate")).toBeDisabled();
  await expect(editor(page).getByLabel("Catalog name", { exact: true })).toHaveValue("Unconfirmed synthetic edit");
  const release = pilot.hold("GET", `${head}/history`, { data: { items: pilot.events.get(head), next_after: null } });
  await button(page, "Read current record and history").click();
  await expect.poll(() => callPaths(pilot).includes(`GET ${head}/history`)).toBe(true);
  await expect(button(page, "Save draft")).toBeDisabled();
  await expect(button(page, "Discard local input and continue from these reads")).toHaveCount(0);
  release();
  await expect(button(page, "Discard local input and continue from these reads")).toBeEnabled();
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Discard local input and continue from these reads").click();
  await expect(editor(page)).toBeVisible();
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Discard local input and continue from these reads").click();
  await expect(editor(page)).toHaveCount(0);
  expect(pilot.writes()).toHaveLength(1);
});

test("server separation check is not inferred from null draft governance or incomplete history; generic 403 clears all data", async ({ page, pilot }) => {
  pilot.setHead("validated", 3);
  pilot.events.set(head, []); // An empty filtered page cannot establish eligibility.
  await signIn(page);
  await browse(page);
  await expect(button(page, "Review")).toBeEnabled();
  await expect(page.getByText(/Server also checks that you have never edited this version\./).first()).toBeVisible();
  pilot.once("POST", `${head}/review`, { status: 403, code: "access-denied", outcome: "not-applied" });
  await button(page, "Review").click();
  await expect(page.getByRole("status")).toContainText("Session or access changed");
  await expect(page.getByRole("heading", { name: original.name, exact: true })).toHaveCount(0);
  await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
  await expect(page.getByText(/you (are|were) (an|the) editor/i)).toHaveCount(0);
  expect(pilot.writes()).toHaveLength(1);
  expect(pilot.writes()[0].body).toEqual({ expected_revision: 3 });
});

test("validate review publish consume returned revisions; history inspection never supplies an action baseline", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await button(page, "Validate").click();
  await expect(button(page, "Review")).toBeEnabled();
  await button(page, "Review").click();
  await expect(button(page, "Publish")).toBeEnabled();
  page.once("dialog", async dialog => {
    expect(dialog.message()).toContain(catalogId);
    expect(dialog.message()).toContain(version);
    expect(dialog.message()).toContain("3");
    await dialog.accept();
  });
  await button(page, "Publish").click();
  await expect(button(page, "Retire")).toBeEnabled();
  expect(pilot.writes().map(call => ({ path: call.path, body: call.body }))).toEqual([
    { path: `${head}/validate`, body: { expected_revision: 1 } },
    { path: `${head}/review`, body: { expected_revision: 2 } },
    { path: `${head}/publish`, body: { expected_revision: 3 } },
  ]);
  await button(page, "Inspect revision 1").click();
  await expect(page.getByText(/historical/i).first()).toBeVisible();
  await expect(button(page, "Retire")).toBeDisabled();
  await button(page, "Return to current").click();
  await expect(button(page, "Retire")).toBeEnabled();
  expect(pilot.writes()).toHaveLength(3);
});

test("assignment sends the exact five-field release pin; retirement blocks resolution and unassignment retains revision/history", async ({ page, pilot }) => {
  const published = pilot.setHead("published", 7);
  await signIn(page);
  await browse(page);
  await openAssignments(page);
  await expect(page.getByText("Unassigned. No fallback target.", { exact: true })).toBeVisible();
  await button(page, "Assign ontology").click();
  await expect(page.getByLabel("Proposed catalog", { exact: true })).toHaveValue("");
  await page.getByLabel("Proposed catalog", { exact: true }).selectOption(catalogId);
  await expect(page.getByLabel("Exact published version", { exact: true })).toHaveValue("");
  await page.getByLabel("Exact published version", { exact: true }).selectOption(version);
  page.once("dialog", async dialog => {
    expect(dialog.message()).toContain(useCase);
    expect(dialog.message()).toContain(published.release.release_id);
    await dialog.accept();
  });
  await button(page, "Save assignment").click();
  expect(pilot.writes()[0].body).toEqual({ expected_revision: 0, target: published.release });
  await button(page, "Check pinned release").click();
  await expect(page.getByText("Active at this check", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Pinned release check", exact: true }))
    .toContainText("No continued-use guarantee or data query.");
  await button(page, "Close assignments").click();
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Retire").click();
  await expect(button(page, "Retire")).toBeDisabled();
  expect(pilot.writes()[1].body).toEqual({ expected_revision: 7 });
  await openAssignments(page);
  await button(page, "Check pinned release").click();
  await expect(page.getByRole("alert")).toContainText(/retired/i);
  await expect(page.getByText("Active at this check", { exact: true })).toHaveCount(0);
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Unassign ontology").click();
  expect(pilot.writes()[2].body).toEqual({ expected_revision: 1 });
  await expect(page.getByRole("status")).toContainText(/revision 2/i);
  await expect(page.getByText("Unassigned. No fallback target.", { exact: true })).toBeVisible();
  expect(pilot.assignment).toMatchObject({ revision: 2, target: null });
  expect(pilot.assignmentEvents).toMatchObject([
    { revision: 1, action: "assign", previous_target: null, target: published.release },
    { revision: 2, action: "unassign", previous_target: published.release, target: null },
  ]);
  // Historical targets are retained visibly, but never treated as current.
  await expect(page.getByText(published.release.release_id, { exact: false }).first()).toBeVisible();
});

test("dirty/pending forms lock navigation; keyboard cancel restores focus and signout cancellation preserves edits", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await button(page, "Edit draft").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "Draft authoring", exact: true }).getByRole("heading").first()).toBeFocused();
  await expect(page.getByLabel("Catalog", { exact: true })).toBeDisabled();
  await editor(page).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Sign out").click();
  await expect(editor(page).getByLabel("Catalog name", { exact: true })).toHaveValue("Unconfirmed synthetic edit");
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Cancel editing").focus();
  await page.keyboard.press("Enter");
  await expect(button(page, "Edit draft")).toBeFocused();
  await edit(page);
  await editor(page).getByLabel("Catalog name", { exact: true }).fill("Synthetic pending save");
  const release = pilot.hold("PUT", head, { data: pilot.record("draft", 2) });
  await button(page, "Save draft").click();
  await expect.poll(() => pilot.writes().length).toBe(1);
  await expect(button(page, "Save draft")).toBeDisabled();
  await expect(button(page, "Refresh")).toBeDisabled();
  await expect(button(page, "Use-case assignments")).toBeDisabled();
  await expect(page.locator('[aria-busy="true"]').first()).toBeVisible();
  release();
  await expect(editor(page)).toHaveCount(0);
  await expect(button(page, "Edit draft")).toBeFocused();
  expect(pilot.writes()).toHaveLength(1);
});

for (const reason of ["account-change", "401", "sign-out"] as const) {
  test(`${reason} clears dirty and pending content; late responses cannot resurrect an old context`, async ({ page, pilot }) => {
    await signIn(page);
    await browse(page);
    await edit(page);
    await editor(page).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
    const release = pilot.hold("PUT", head, reason === "401" ?
      { status: 401, code: "authentication-required", outcome: "not-applied" } :
      { data: pilot.record("draft", 2) });
    await button(page, "Save draft").click();
    await expect.poll(() => pilot.writes().length).toBe(1);
    if (reason === "account-change") await page.evaluate(() => window.dispatchEvent(new Event("pilot-test-account-change")));
    else if (reason === "sign-out") {
      page.once("dialog", dialog => dialog.accept());
      await button(page, "Sign out").click();
    }
    release();
    await expect(editor(page)).toHaveCount(0);
    await expect(page.getByLabel("Catalog", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("heading", { name: original.name, exact: true })).toHaveCount(0);
    await expect(button(page, "Sign in with Government Entra")).toBeVisible();
    await expect(page.getByRole("status")).not.toContainText(/\bsaved\b|revision 2/i);
    await noStoredSecrets(page);
    expect(pilot.writes()).toHaveLength(1);
  });
}

test("malformed mutation success is uncertain, not a confirmed save or permission to resubmit", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await edit(page);
  await editor(page).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
  pilot.once("PUT", head, { data: pilot.record("draft", 2), corrupt: "request-id" });
  await button(page, "Save draft").click();
  await expect(page.getByRole("alert")).toContainText("Outcome unknown");
  await expect(button(page, "Save draft")).toBeDisabled();
  await expect(button(page, "Read current record and history")).toBeEnabled();
  await expect(page.getByRole("status")).not.toContainText(/saved|revision 2/i);
  expect(pilot.writes()).toHaveLength(1);
});

test("definitely unapplied validation errors are linked and keyboard accessible; only corrected human submission saves", async ({ page, pilot }) => {
  await signIn(page);
  await browse(page);
  await edit(page);
  await editor(page).getByLabel("Catalog name", { exact: true }).fill("Synthetic rejected name");
  pilot.once("PUT", head, { status: 422, code: "validation-failed", outcome: "not-applied",
    issues: [{ path: "catalog.name", code: "minLength" }] });
  await button(page, "Save draft").click();
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("catalog.name");
  await expect(alert).not.toContainText("Synthetic rejected name");
  const field = editor(page).getByLabel("Catalog name", { exact: true });
  await expect(field).toHaveValue("Synthetic rejected name");
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAttribute("aria-describedby", /.+/);
  const link = alert.getByRole("link").first();
  await link.focus();
  await page.keyboard.press("Enter");
  await expect(field).toBeFocused();
  expect(pilot.writes()).toHaveLength(1);
  await field.fill("Corrected synthetic name");
  await button(page, "Save draft").click();
  await expect(editor(page)).toHaveCount(0);
  expect(pilot.writes()).toHaveLength(2);
  expect(pilot.writes()[1].body.expected_revision).toBe(1);
});

test("a stale assignment retains proposed exact release until confirmed discard, never refreshes and retries", async ({ page, pilot }) => {
  const published = pilot.setHead("published", 7);
  await signIn(page);
  await openAssignments(page);
  await button(page, "Assign ontology").click();
  await page.getByLabel("Proposed catalog", { exact: true }).selectOption(catalogId);
  await page.getByLabel("Exact published version", { exact: true }).selectOption(version);
  // Another assignment writer advanced the independent revision.
  pilot.assignment = { use_case_id: useCase, revision: 4, target: published.release, target_state: "published" };
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Save assignment").click();
  await expect(page.getByRole("alert"), "One actionable assignment-conflict announcement").toHaveCount(1);
  await expect(page.getByRole("alert")).toContainText(/preserved/i);
  await expect(page.getByLabel("Exact published version", { exact: true })).toHaveValue(version);
  await expect(button(page, "Save assignment")).toBeDisabled();
  expect(pilot.writes()[0].body).toEqual({ expected_revision: 0, target: published.release });
  page.once("dialog", dialog => dialog.dismiss());
  await button(page, "Discard selection and reload assignment").click();
  await expect(page.getByLabel("Exact published version", { exact: true })).toHaveValue(version);
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Discard selection and reload assignment").click();
  await expect(page.getByLabel("Exact published version", { exact: true })).toHaveCount(0);
  expect(pilot.writes()).toHaveLength(1);
});

test("paged history continuation is opaque and filtered empty history is not proof of no editors", async ({ page, pilot }) => {
  pilot.setHead("validated", 3);
  pilot.once("GET", `${head}/history`, { data: { items: [], next_after: 2 } });
  await signIn(page);
  await browse(page);
  await expect(page.getByText("No visible events on this page.", { exact: true })).toBeVisible();
  await expect(page.getByText("Pages are not a snapshot. Refresh to read from the beginning.", { exact: true }).first()).toBeVisible();
  await expect(button(page, "Review")).toBeEnabled();
  await button(page, "Next history page").click();
  const pages = pilot.calls.filter(call => call.path === `${head}/history`);
  expect(pages).toHaveLength(2);
  expect(new URLSearchParams(pages[0].query).get("limit")).toBe("50");
  expect(new URLSearchParams(pages[0].query).has("after_revision")).toBe(false);
  expect(new URLSearchParams(pages[1].query).get("after_revision")).toBe("2");
});

for (const lexeme of ["2.0000000000000001", "1.9999999999999999999", "2.0000000000000001e0", "9007199254740991.1",
  "2.0", "2e0", "9007199254740992"]) {
  test(`raw noninteger revision ${lexeme} is rejected on read, never rounded into a mutation baseline`, async ({ page, pilot }) => {
    pilot.once("GET", head, { data: pilot.record("draft", 2), rawRevision: lexeme });
    await signIn(page);
    await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
    await page.getByLabel("Version", { exact: true }).selectOption(version);
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByRole("heading", { name: original.name, exact: true })).toHaveCount(0);
    await expect(button(page, "Edit draft")).toHaveCount(0);
    expect(pilot.writes()).toHaveLength(0);
  });
  test(`raw noninteger revision ${lexeme} in mutation success locks as unknown, never confirms or retries`, async ({ page, pilot }) => {
    await signIn(page);
    await browse(page);
    await edit(page);
    await editor(page).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
    pilot.once("PUT", head, { data: pilot.record("draft", 2), rawRevision: lexeme });
    await button(page, "Save draft").click();
    await expect(page.getByRole("alert")).toContainText("Outcome unknown");
    await expect(button(page, "Save draft")).toBeDisabled();
    await expect(button(page, "Read current record and history")).toBeEnabled();
    await expect(editor(page).getByLabel("Catalog name", { exact: true })).toHaveValue("Unconfirmed synthetic edit");
    await expect(page.getByRole("status")).not.toContainText(/\bsaved\b|revision 2/i);
    expect(pilot.writes()).toHaveLength(1);
  });
}

test("escaped revision keys cannot bypass raw-lexeme checks, and fractional history continuations never become requests", async ({ page, pilot }) => {
  pilot.once("GET", head, { data: pilot.record("draft", 2), rawRevision: "2.0000000000000001", escapeRevisionKey: true });
  await signIn(page);
  await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(button(page, "Edit draft")).toHaveCount(0);
  pilot.once("GET", `${head}/history`, { data: { items: [], next_after: 2 }, rawContinuation: "2.0000000000000001" });
  await button(page, "Reload current version").click();
  const historyRegion = page.getByRole("region", { name: "Catalog history", exact: true });
  await expect(historyRegion.getByRole("alert")).toBeVisible();
  await expect(historyRegion.getByRole("button", { name: "Next history page", exact: true })).toBeDisabled();
  expect(pilot.calls.filter(call => call.path === `${head}/history`)).toHaveLength(1);
  expect(pilot.writes()).toHaveLength(0);
});
