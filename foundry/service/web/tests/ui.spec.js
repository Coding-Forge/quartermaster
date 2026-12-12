import { expect, test } from "@playwright/test";

const requestId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const config = {
  enabled: true,
  tenant_id: "11111111-1111-4111-8111-111111111111",
  client_id: "33333333-3333-4333-8333-333333333333",
  api_scope: "api://22222222-2222-4222-8222-222222222222/access_as_user",
};

async function prepare(page, {
  enabled = true, signInFails = false, tokenFails = false, assisted = false, explorationCheck = false,
  explorationQuestions = false,
} = {}) {
  await page.route("**/web-config", (route) => route.fulfill({ json: {
    ...config, enabled, ...(assisted ? { assisted_questions: true, default_snapshot: "2026-12-01" } : {}),
    ...(explorationCheck ? { exploration_check: true } : {}),
    ...(explorationQuestions ? { exploration_questions: true, question_routing: true } : {}),
  } }));
  await page.route("**/assets/auth.js", (route) => route.fulfill({
    contentType: "text/javascript",
    body: `export async function createAuth() {
      return {
        async signIn() { ${signInFails ? 'throw new Error("private sign-in details");' : ""} },
        async token() { ${tokenFails ? 'throw new Error("private token details");' : 'return "synthetic-browser-test-token";'} },
        async clear() {}
      };
    }`,
  }));
  await page.goto("/");
  if (enabled) await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeEnabled();
}

async function signIn(page) {
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeEnabled();
}

async function explorationRoute(page, handler) {
  await page.route("**/questions", (route) => handler({
    request: () => route.request(),
    abort: () => route.abort(),
    fulfill: (options) => route.fulfill(options.json ? {
      ...options,
      json: {
        request_id: requestId, tool_result: null,
        routing: { workflow: "exploration", source_scope: "Separate configured exploration Warehouse" },
        ...options.json,
      },
    } : options),
  }));
}

test("provided branding and favicon assets load from the same origin", async ({ page }) => {
  await prepare(page);
  const icon = page.locator("header .brand img");
  await expect(icon).toBeVisible();
  await expect(icon).toHaveJSProperty("complete", true);
  expect(await icon.evaluate((image) => image.naturalWidth)).toBeGreaterThan(0);
  for (const link of await page.locator('link[rel="icon"], link[rel="apple-touch-icon"]').all()) {
    const href = await link.getAttribute("href");
    const response = await page.request.get(href);
    expect(response.ok()).toBeTruthy();
    expect(response.headers()["content-type"]).toMatch(/^image\//);
    expect(new URL(response.url()).origin).toBe(new URL(page.url()).origin);
    const sizes = await link.getAttribute("sizes");
    if (sizes && response.headers()["content-type"].startsWith("image/png")) {
      const bytes = await response.body();
      expect(sizes).toBe(`${bytes.readUInt32BE(16)}x${bytes.readUInt32BE(20)}`);
    }
  }
});

for (const [label, expected, tool] of [
  ["Supplier delay", "slips 60 days", "get_program_exposure"],
  ["Sole-source EOL", "within 18 months", "get_obsolescence_exposure"],
  ["Supplier indicators", "risk as of", "get_supplier_risk_drivers"],
]) {
  test(`${label} displays readable answer, expandable evidence and correlation`, async ({ page }) => {
    const calls = [];
    await page.route("**/ask", async (route) => {
      calls.push(route.request());
      await route.fulfill({ json: {
        request_id: requestId,
        answer: "Synthetic evidence for DEMO-PROG-001.\nNo schedule impact calculated.",
        tool_result: { tool_name: tool, authorized_program_scope: ["DEMO-PROG-001"], source: "<img src=x onerror=alert(1)>" },
      } });
    });
    await prepare(page);
    await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
    await signIn(page);
    await page.getByRole("button", { name: label, exact: true }).click();
    await expect(page.getByLabel("Your question")).toHaveValue(new RegExp(expected));
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#answer")).toContainText("DEMO-PROG-001");
    await expect(page.locator("#request-id")).toContainText(requestId);
    await expect(page.locator("#evidence")).not.toBeVisible();
    await page.getByText("Source evidence", { exact: true }).click();
    await expect(page.locator("#evidence")).toContainText(tool);
    await expect(page.locator("#evidence img")).toHaveCount(0);
    expect(calls).toHaveLength(1);
    expect(calls[0].postDataJSON()).toEqual({ question: expect.stringContaining(expected) });
    expect(calls[0].headers().authorization).toBe("Bearer synthetic-browser-test-token");
    expect(await page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])))
      .not.toContain("synthetic-browser-test-token");
    await page.getByRole("button", { name: "Clear session" }).click();
    await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
    await expect(page.locator("#result")).not.toBeVisible();
  });
}

test("loading blocks duplicate submissions and a failed next request clears prior evidence", async ({ page }) => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  let count = 0;
  await page.route("**/ask", async (route) => {
    count++;
    if (count === 1) {
      await pending;
      return route.fulfill({ json: { request_id: requestId, answer: "First answer", tool_result: { source: "first" } } });
    }
    return route.fulfill({ status: 503, json: { detail: `Exposure service unavailable. Request ID: ${requestId}` } });
  });
  await prepare(page);
  await signIn(page);
  await page.getByLabel("Your question").fill("First independent synthetic question");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("Checking authorized evidence");
  release();
  await expect(page.locator("#answer")).toHaveText("First answer");
  await page.getByLabel("Your question").fill("Second independent synthetic question");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.getByRole("alert")).toContainText(requestId);
  await expect(page.locator("#result")).not.toBeVisible();
  await expect(page.locator("#answer")).toHaveText("");
  expect(count).toBe(2);
});

for (const [status, message] of [
  [401, "session was rejected"], [403, "cannot access the requested program or its Fabric data"],
  [422, "question was rejected"], [429, "pilot is busy"],
  [502, "could not verify an answer"],
]) {
  test(`HTTP ${status} is handled without raw details or retry`, async ({ page }) => {
    let count = 0;
    await page.route("**/ask", (route) => {
      count++;
      return route.fulfill({ status, json: { detail: "private backend details" } });
    });
    await prepare(page);
    await signIn(page);
    await page.getByLabel("Your question").fill("Synthetic question");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.getByRole("alert")).toContainText(message);
    await expect(page.getByRole("alert")).not.toContainText("private");
    expect(count).toBe(1);
    if (status === 401) await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
  });
}

test("disabled browser configuration does not enable sign-in", async ({ page }) => {
  await prepare(page, { enabled: false });
  await expect(page.getByRole("status")).toContainText("not configured");
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeDisabled();
});

test("the exploration controls stay hidden when not configured", async ({ page }) => {
  await prepare(page);
  await signIn(page);
  await expect(page.getByRole("button", { name: "Run exploration check" })).toBeHidden();
  await expect(page.getByLabel("Question mode", { exact: true })).toBeHidden();
  await expect(page.locator("textarea")).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Show available data" })).toBeHidden();
});

test("one question box automatically renders either workflow and clears cross-source results", async ({ page }) => {
  const calls = [];
  await page.route("**/questions", (route) => {
    calls.push(route.request().postDataJSON());
    const supply = calls.length === 2;
    return route.fulfill({ json: {
      request_id: requestId, status: "answered",
      routing: { workflow: supply ? "supply_chain" : "exploration", source_scope: supply ? "Supply-chain Gold" : "Separate exploration Warehouse" },
      answer: supply ? "Verified supply answer" : "Recorded date.",
      tool_result: supply ? { source: "Gold" } : null,
      ...(supply ? {} : { evidence: {
        view: "dbo.qm_program_001", columns: ["AsOfDate"], rows: [["2026-12-01"]], truncated: false,
      } }),
    } });
  });
  await prepare(page, { assisted: true, explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  await expect(page.locator("textarea")).toHaveCount(1);
  await expect(page.locator("select")).toHaveCount(0);
  await page.getByLabel("Snapshot date", { exact: true }).fill("");
  await question.fill("Show the snapshot date for Program 001");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#exploration-table")).toContainText("2026-12-01");
  await expect(page.locator("#routing-context")).toContainText("Separate exploration Warehouse");
  await expect(page.locator("#exploration-request")).toContainText(requestId);
  await question.fill("Tell me about supplies");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#answer")).toHaveText("Verified supply answer");
  await expect(page.locator("#exploration-table")).toHaveText("");
  await expect(page.locator("#exploration-source")).toHaveText("");
  await expect(page.locator("#routing-context")).toContainText("Supply-chain Gold");
  await question.fill("Show the snapshot date for Program 001");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#exploration-table")).toContainText("2026-12-01");
  await expect(page.locator("#result")).toBeHidden();
  expect(calls).toHaveLength(3);
  expect(calls.every((body) => !("route" in body) && !("mode" in body))).toBe(true);
  expect(calls[0]).toEqual({ question: "Show the snapshot date for Program 001", clarification_context: [] });
});

test("automatic routing preserves draft length, blocks duplicate requests and clears on session reset", async ({ page }) => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  let calls = 0;
  await explorationRoute(page, async (route) => {
    calls++;
    await pending;
    await route.fulfill({ json: { status: "unsupported", answer: "Use recorded fields.", evidence: null } });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  const draft = "x".repeat(1001);
  await question.fill(draft);
  await expect(question).toHaveValue(draft);
  await expect(question).toHaveAttribute("maxlength", "4000");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await question.fill("Show the snapshot date for Program 001");
  const submit = page.getByRole("button", { name: "Ask question" });
  await submit.click();
  await expect(question).toBeDisabled();
  await expect(submit).toBeDisabled();
  release();
  await expect(page.locator("#clarification-answer")).toHaveText("Use recorded fields.");
  expect(calls).toBe(1);
  await expect(page.locator("textarea")).toHaveCount(1);
  await page.getByRole("button", { name: "Clear session" }).click();
  await expect(page.locator("#routing-context")).toHaveText("");
  await expect(page.locator("#exploration-panel")).toBeHidden();
});

test("ambiguous data scope is clarified without a mode picker and only clarification replies retain context", async ({ page }) => {
  const calls = [];
  const clarification = "Do you mean the curated supply-chain snapshot or the separate exploration Warehouse?";
  await page.route("**/questions", (route) => {
    calls.push(route.request().postDataJSON());
    const clarify = calls.length % 2 === 1;
    return route.fulfill({ json: {
      request_id: requestId, status: clarify ? "clarification" : "answered",
      routing: { workflow: clarify ? "clarify_source" : "supply_chain", source_scope: clarify ? null : "Supply-chain Gold" },
      answer: clarify ? clarification : "Verified Gold overview",
      tool_result: clarify ? null : { source: "Gold" },
    } });
  });
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  const submit = page.getByRole("button", { name: "Ask question" });
  await question.fill("How many suppliers?");
  await submit.click();
  await expect(page.locator("#clarification-answer")).toHaveText(clarification);
  await expect(page.locator("select")).toHaveCount(0);
  await expect(page.locator("#result")).toBeHidden();
  await question.fill("The supply-chain snapshot");
  await submit.click();
  await expect(page.locator("#answer")).toHaveText("Verified Gold overview");
  expect(calls[1].clarification_context).toEqual([
    { role: "user", content: "How many suppliers?" }, { role: "assistant", content: clarification },
  ]);
  await question.fill("How many parts?");
  await submit.click();
  await expect(page.locator("#clarification")).toBeVisible();
  expect(calls[2].clarification_context).toEqual([]);
  await page.getByRole("button", { name: "Start a new question" }).click();
  await question.fill("Summarize my supplies");
  await submit.click();
  await expect(page.locator("#answer")).toHaveText("Verified Gold overview");
  expect(calls[3].clarification_context).toEqual([]);
});

test("an invalid automatic route clears prior evidence without client-side fallback", async ({ page }) => {
  let calls = 0;
  let legacy = 0;
  await page.route("**/ask", (route) => { legacy++; return route.abort(); });
  await page.route("**/exploration/ask", (route) => { legacy++; return route.abort(); });
  await page.route("**/questions", (route) => route.fulfill({ json: {
    request_id: requestId, status: "answered", answer: "Unverified response",
    routing: { workflow: calls++ ? "other_database" : "supply_chain", source_scope: "Supply-chain Gold" },
    tool_result: { source: "Gold" },
  } }));
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  await page.getByLabel("Your question").fill("Summarize my supplies");
  const submit = page.getByRole("button", { name: "Ask question" });
  await submit.click();
  await expect(page.locator("#result")).toBeVisible();
  await submit.click();
  await expect(page.getByRole("alert")).toHaveText("The service returned an unexpected route.");
  await expect(page.locator("#result")).toBeHidden();
  await expect(page.locator("#routing-context")).toHaveText("");
  expect(calls).toBe(2);
  expect(legacy).toBe(0);
});

const schemaView = (restricted = false) => ({
  name: `dbo.qm_exploration_program_001${restricted ? "_restricted" : ""}`,
  columns: [
    { name: "ProgramId", type: "varchar" },
    { name: "AsOfDate", type: "date" },
    ...(restricted
      ? [{ name: "IsSynthetic", type: "bit" }]
      : [{ name: "PartId", type: "varchar" }, { name: "SupplierId", type: "varchar" }]),
  ],
});

for (const restricted of [false, true]) {
  test(`available exploration data displays only returned ${restricted ? "restricted" : "regular"} metadata`, async ({ page }) => {
    const requests = [];
    const view = schemaView(restricted);
    await page.route("**/exploration/schema", (route) => {
      requests.push(route.request());
      return route.fulfill({ json: { views: [view] } });
    });
    await prepare(page, { explorationQuestions: true });
    const button = page.getByRole("button", { name: "Show available data" });
    await expect(button).toBeHidden();
    await signIn(page);
    expect(requests).toHaveLength(0);
    await button.click();
    const schema = page.getByRole("region", { name: "Available data" });
    await expect(schema.getByRole("heading")).toHaveText(view.name);
    await expect(schema.getByRole("listitem")).toHaveText(view.columns.map(({ name, type }) => `${name} (${type})`));
    if (restricted) await expect(schema).not.toContainText(/PartId|SupplierId/);
    expect(requests).toHaveLength(1);
    expect(requests[0].method()).toBe("GET");
    expect(requests[0].headers().authorization).toBe("Bearer synthetic-browser-test-token");
  });
}

test("available exploration data refreshes permissions, handles no views, and clears on session changes", async ({ page }) => {
  const responses = [
    { views: [schemaView(), { name: "dbo.additional_view", columns: [{ name: "ProgramId", type: "varchar" }] }] },
    { views: [schemaView(true)] },
    { views: [] },
    { views: [schemaView(true)] },
  ];
  let calls = 0;
  await page.route("**/exploration/schema", (route) => route.fulfill({ json: responses[calls++] }));
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const button = page.getByRole("button", { name: "Show available data" });
  const schema = page.locator("#exploration-schema");
  await button.click();
  await expect(schema.getByRole("heading")).toHaveText([schemaView().name, "dbo.additional_view"]);
  await button.click();
  await expect(schema.getByRole("heading")).toHaveText(schemaView(true).name);
  await expect(schema).not.toContainText(/PartId|SupplierId|additional_view/);
  await button.click();
  await expect(page.locator("#exploration-schema-status")).toContainText("No supported views are currently available");
  await expect(schema).toBeHidden();
  await expect(schema).toHaveText("");
  await button.click();
  await expect(schema).toBeVisible();
  await page.getByRole("button", { name: "Clear session" }).click();
  await expect(page.locator("#identity")).toHaveText("Signed out");
  await expect(schema).toHaveText("");
  await signIn(page);
  await expect(schema).toBeHidden();
  expect(calls).toBe(4);
});

for (const [label, failure, message] of [
  ["denied", { status: 403, json: { detail: `Private provider details. Request ID: ${requestId}` } },
    `Your account cannot access available exploration data. Request ID: ${requestId}`],
  ["expired", { status: 401, json: { detail: "Private provider details" } },
    "Sign in again before viewing available data."],
  ["malformed", { json: { views: [schemaView(), { name: "<img src=x onerror=alert(1)>", columns: [] }] } },
    "Available data returned an unexpected response."],
  ["disconnected", null, "Available data could not be loaded. Try again later."],
]) {
  test(`a ${label} available exploration data refresh clears previous metadata`, async ({ page }) => {
    let calls = 0;
    await page.route("**/exploration/schema", (route) => {
      if (!calls++) return route.fulfill({ json: { views: [schemaView()] } });
      return failure ? route.fulfill(failure) : route.abort();
    });
    await prepare(page, { explorationQuestions: true });
    await signIn(page);
    const button = page.getByRole("button", { name: "Show available data" });
    const schema = page.locator("#exploration-schema");
    await button.click();
    await expect(schema).toContainText("SupplierId");
    await button.click();
    await expect(page.locator("#exploration-schema-status")).toHaveText(message);
    await expect(schema).toBeHidden();
    await expect(schema).toHaveText("");
    await expect(schema.locator("img")).toHaveCount(0);
    expect(calls).toBe(2);
  });
}

test("available exploration data does not request metadata when token renewal fails", async ({ page }) => {
  let calls = 0;
  await page.route("**/exploration/schema", (route) => { calls++; return route.abort(); });
  await prepare(page, { explorationQuestions: true, tokenFails: true });
  await signIn(page);
  await page.getByRole("button", { name: "Show available data" }).click();
  await expect(page.locator("#exploration-schema-status")).toHaveText("Sign in again before viewing available data.");
  await expect(page.locator("#exploration-schema")).toBeHidden();
  expect(calls).toBe(0);
});

test("the signed-in exploration check verifies only the fixed validation cases", async ({ page }) => {
  const view = "dbo.qm_exploration_program_001";
  const calls = [];
  await page.route("**/exploration/*", async (route) => {
    const request = route.request();
    calls.push(request);
    if (request.method() === "GET") return route.fulfill({ json: {
      views: [{ name: view, columns: ["ProgramId", "AsOfDate", "SupplierId", "PartId"].map((name) => ({ name })) }],
    } });
    const sql = request.postDataJSON().sql;
    if (sql.includes("qm_exploration_fixture") || sql.includes("_restricted")) {
      return route.fulfill({ status: 422, json: { detail: "Query is outside the supported exploration contract." } });
    }
    return route.fulfill({ json: {
      view, columns: ["SupplierId", "PartId"], truncated: false,
      rows: sql.includes("DEMO-PROG-001") ? [["DEMO-SUP-001", "DEMO-PART-001"]] : [],
    } });
  });
  await prepare(page, { explorationCheck: true });
  const button = page.getByRole("button", { name: "Run exploration check" });
  await expect(button).toBeHidden();
  await signIn(page);
  await button.click();
  await expect(page.locator("#exploration-check-status")).toContainText("Passed: Program 001 only");
  expect(calls.map((request) => request.method())).toEqual(["GET", "POST", "POST", "POST", "POST", "POST"]);
  expect(calls.every((request) => request.headers().authorization === "Bearer synthetic-browser-test-token")).toBe(true);
});

test("the exploration check stops on failure and reports only a safe correlation", async ({ page }) => {
  let queries = 0;
  await page.route("**/exploration/query", (route) => { queries++; return route.abort(); });
  await page.route("**/exploration/schema", (route) => route.fulfill({
    status: 503,
    json: { detail: `Private provider details. Request ID: ${requestId}` },
  }));
  await prepare(page, { explorationCheck: true });
  await signIn(page);
  await page.getByRole("button", { name: "Run exploration check" }).click();
  const status = page.locator("#exploration-check-status");
  await expect(status).toHaveText(`Exploration check failed. Schema discovery: unexpected HTTP 503. Request ID: ${requestId}`);
  expect(queries).toBe(0);
});

test("automatically routed exploration uses the unified authenticated route and renders only returned evidence", async ({ page }) => {
  const calls = [];
  let chat = 0;
  await page.route("**/exploration/schema", (route) => route.fulfill({ json: { views: [schemaView()] } }));
  await page.route("**/ask", (route) => { chat++; return route.abort(); });
  await explorationRoute(page, async (route) => {
    calls.push(route.request());
    if (calls.length > 1) return route.fulfill({ json: {
      status: "no_evidence", answer: "No matching rows found.",
      evidence: { view: "dbo.qm_program_001", columns: ["PartId", "SupplierId"], rows: [], truncated: false },
    } });
    return route.fulfill({ json: {
      status: "answered", answer: "Recorded data for DEMO-PROG-001.",
      evidence: {
        view: "dbo.qm_program_001", columns: ["PartId", "SupplierId"],
        rows: [["DEMO-PART-001", "DEMO-SUP-001"]], truncated: true,
      },
    } });
  });
  await prepare(page, { explorationQuestions: true });
  const question = page.getByLabel("Your question");
  await expect(page.getByLabel("Question mode", { exact: true })).toBeHidden();
  await signIn(page);
  await page.getByRole("button", { name: "Show available data" }).click();
  await expect(page.locator("#exploration-schema")).toBeVisible();
  const button = page.getByRole("button", { name: "Ask question" });
  const prompt = "Which supplier provides each part for Program 001?";
  await question.fill(prompt);
  await button.click();
  const table = page.getByRole("table", { name: "Warehouse results" });
  await expect(table.getByRole("columnheader")).toHaveText(["PartId", "SupplierId"]);
  await expect(table.getByRole("cell")).toHaveText(["DEMO-PART-001", "DEMO-SUP-001"]);
  await expect(page.locator("#exploration-schema")).toHaveText("");
  await expect(page.locator("#exploration-schema")).toBeHidden();
  await expect(page.locator("#exploration-source")).toHaveText("Source: dbo.qm_program_001. Results were truncated.");
  expect(calls[0].postDataJSON()).toEqual({ question: prompt, clarification_context: [] });
  expect(calls[0].headers().authorization).toBe("Bearer synthetic-browser-test-token");
  await question.fill("Which supplier provides each part for Program 002?");
  await button.click();
  await expect(page.locator("#exploration-status")).toHaveText("No matching rows found.");
  await expect(table).toBeHidden();
  expect(chat).toBe(0);
});

test("exploration renders count evidence including zero and exact large counts", async ({ page }) => {
  const counts = [
    { columns: ["RowCount"], rows: [[0]], answer: "Recorded row count for DEMO-PROG-002: 0." },
    { columns: ["DistinctCount"], rows: [["9007199254740993"]], answer: "Recorded distinct non-null SupplierId count for DEMO-PROG-001: 9007199254740993." },
  ];
  let calls = 0;
  await explorationRoute(page, (route) => {
    const { answer, ...evidence } = counts[calls++];
    return route.fulfill({ json: {
      status: "answered", answer,
      evidence: { view: "dbo.qm_program_001", truncated: false, ...evidence },
    } });
  });
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  const table = page.getByRole("table", { name: "Warehouse results" });
  for (const [index, prompt] of [
    "How many rows are recorded for Program 002?",
    "How many distinct suppliers are recorded for Program 001?",
  ].entries()) {
    await question.fill(prompt);
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(table.getByRole("columnheader")).toHaveText(counts[index].columns);
    await expect(table.getByRole("cell")).toHaveText(String(counts[index].rows[0][0]));
    await expect(page.locator("#exploration-status")).toHaveText(counts[index].answer);
    await expect(page.locator("#exploration-source")).toHaveText("Source: dbo.qm_program_001.");
  }
});

test("exploration renders grouped counts, null groups and exact values, then clears empty results", async ({ page }) => {
  let calls = 0;
  await explorationRoute(page, (route) => route.fulfill({ json: calls++ ? {
    status: "no_evidence", answer: "No matching groups were found.",
    evidence: { view: "dbo.qm_program_001", columns: ["SupplierId", "DistinctCount"], rows: [], truncated: false },
  } : {
    status: "answered", answer: "Recorded distinct non-null PartId counts by SupplierId for DEMO-PROG-001.",
    evidence: {
      view: "dbo.qm_program_001", columns: ["SupplierId", "DistinctCount"],
      rows: [[null, 0], ["DEMO-SUP-001", "9007199254740993"]], truncated: true,
    },
  } }));
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  await question.fill("How many distinct parts are recorded per supplier for Program 001?");
  await page.getByRole("button", { name: "Ask question" }).click();
  const table = page.getByRole("table", { name: "Warehouse results" });
  await expect(table.getByRole("columnheader")).toHaveText(["SupplierId", "DistinctCount"]);
  await expect(table.getByRole("cell")).toHaveText(["Not recorded", "0", "DEMO-SUP-001", "9007199254740993"]);
  await expect(page.locator("#exploration-status")).toContainText("counts by SupplierId");
  await expect(page.locator("#exploration-source")).toHaveText("Source: dbo.qm_program_001. Results were truncated.");
  await question.fill("How many distinct parts are recorded per supplier for Program 002?");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#exploration-status")).toHaveText("No matching groups were found.");
  await expect(table).toBeHidden();
  await expect(page.locator("#exploration-source")).toHaveText("Source: dbo.qm_program_001.");
});

test("exploration displays filtered lookup and count scope as text and clears unsupported results", async ({ page }) => {
  const value = '<img src=x onerror=alert(1)>';
  const scope = `DEMO-PROG-001 where SupplierId equals "${value}"`;
  const answers = [
    { status: "answered", answer: `Recorded data for ${scope}.`, evidence: {
      view: "dbo.qm_program_001", columns: ["PartId"], rows: [["DEMO-PART-001"]], truncated: false,
    } },
    { status: "answered", answer: `Recorded row count for ${scope}: 0.`, evidence: {
      view: "dbo.qm_program_001", columns: ["RowCount"], rows: [[0]], truncated: false,
    } },
    { status: "unsupported", answer: "That request cannot be answered using the available fields.", evidence: null },
  ];
  const prompts = [
    `Show parts for Program 001 where SupplierId equals '${value}'`,
    `Count rows for Program 001 where SupplierId equals '${value}'`,
    "Show parts for Program 001 where HiddenId equals HIDDEN-001",
  ];
  let calls = 0;
  await explorationRoute(page, (route) => {
    expect(route.request().postDataJSON()).toEqual({ question: prompts[calls], clarification_context: [] });
    expect(route.request().headers().authorization).toBe("Bearer synthetic-browser-test-token");
    return route.fulfill({ json: answers[calls++] });
  });
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  const table = page.getByRole("table", { name: "Warehouse results" });
  for (const [index, prompt] of prompts.entries()) {
    await question.fill(prompt);
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator(index < 2 ? "#exploration-status" : "#clarification-answer")).toHaveText(answers[index].answer);
    if (index < 2) {
      await expect(table.getByRole("cell")).toHaveText(String(answers[index].evidence.rows[0][0]));
      await expect(page.locator("#exploration-source")).toHaveText("Source: dbo.qm_program_001.");
    } else {
      await expect(table).toBeHidden();
      await expect(page.locator("#exploration-source")).toBeHidden();
    }
    await expect(page.locator("#exploration-status img")).toHaveCount(0);
  }
  expect(calls).toBe(3);
});

test("exploration asks for a missing program, clears evidence, and carries a bounded clarification reply", async ({ page }) => {
  const prompt = "Show the snapshot date";
  const complete = `${prompt} for Program 001`;
  const clarification = "Which program? Add one program to your question and submit it again.";
  const requests = [];
  await explorationRoute(page, (route) => {
    const request = route.request().postDataJSON();
    requests.push(request);
    return route.fulfill({ json: request.question === prompt
      ? { status: "clarification", answer: clarification, evidence: null }
      : { status: "answered", answer: "Recorded data for DEMO-PROG-001.", evidence: {
        view: "dbo.qm_program_001", columns: ["AsOfDate"], rows: [["2026-12-01"]], truncated: false,
      } } });
  });
  await prepare(page, { explorationQuestions: true });
  await signIn(page);
  const question = page.getByLabel("Your question");
  const button = page.getByRole("button", { name: "Ask question" });
  const table = page.getByRole("table", { name: "Warehouse results" });
  await question.fill(complete);
  await button.click();
  await expect(table.getByRole("cell")).toHaveText("2026-12-01");
  await question.fill(prompt);
  await button.click();
  await expect(page.locator("#clarification-answer")).toHaveText(clarification);
  await expect(table).toBeHidden();
  await expect(page.locator("#exploration-source")).toBeHidden();
  await expect(question).toHaveValue("");
  await question.fill("Program 001");
  await button.click();
  await expect(table.getByRole("cell")).toHaveText("2026-12-01");
  expect(requests).toEqual([
    { question: complete, clarification_context: [] },
    { question: prompt, clarification_context: [] },
    { question: "Program 001", clarification_context: [
      { role: "user", content: prompt }, { role: "assistant", content: clarification },
    ] },
  ]);
});

for (const [label, failure, message] of [
  ["denied", { status: 403, json: { detail: "Private provider details" } }, "Your account cannot access the requested program or its Fabric data."],
  ["malformed", { json: { status: "answered", answer: "Unverified answer", evidence: {
    view: "dbo.qm_program_001", columns: ["AsOfDate"], rows: [["2026-12-01", true]], truncated: false,
  } } }, "Exploration returned an unexpected response."],
]) {
  test(`a ${label} exploration request clears previous evidence`, async ({ page }) => {
    let count = 0;
    await explorationRoute(page, (route) => route.fulfill(count++ ? failure : { json: {
      status: "answered", answer: "Recorded data for DEMO-PROG-001.",
      evidence: {
        view: "dbo.qm_program_001", columns: ["AsOfDate", "IsSynthetic", "Note", "RecordId"],
        rows: [[null, true, "<img src=x onerror=alert(1)>", "9223372036854775807"]], truncated: false,
      },
    } }));
    await prepare(page, { explorationQuestions: true });
    await signIn(page);
    const button = page.getByRole("button", { name: "Ask question" });
    await page.getByLabel("Your question").fill("Show the snapshot date, synthetic status, note, and record ID for Program 001");
    await button.click();
    const table = page.getByRole("table", { name: "Warehouse results" });
    await expect(table.getByRole("cell")).toHaveText(["Not recorded", "true", "<img src=x onerror=alert(1)>", "9223372036854775807"]);
    await expect(table.locator("img")).toHaveCount(0);
    await button.click();
    await expect(page.getByRole("alert")).toHaveText(message);
    await expect(page.locator("#exploration-table")).toHaveText("");
    await expect(page.locator("#exploration-source")).toHaveText("");
  });
}

test("cancelled sign-in stays signed out without displaying identity-provider details", async ({ page }) => {
  await prepare(page, { signInFails: true });
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Sign-in was not completed");
  await expect(page.getByRole("alert")).not.toContainText("private");
  await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
});

test("token renewal failure requires sign-in without sending an API request", async ({ page }) => {
  let count = 0;
  await page.route("**/ask", (route) => { count++; return route.abort(); });
  await prepare(page, { tokenFails: true });
  await signIn(page);
  await page.getByLabel("Your question").fill("Synthetic question");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.getByRole("alert")).toContainText("session needs sign-in");
  await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
  expect(count).toBe(0);
});

test("narrow viewport keeps the question form within the screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await prepare(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await expect(page.getByLabel("Your question")).toBeVisible();
});

test("real MSAL bundle initializes under the service CSP without persisting tokens", async ({ page }) => {
  const failures = [];
  page.on("pageerror", (failure) => failures.push(failure.message));
  await page.route("**/web-config", (route) => route.fulfill({ json: config }));
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeEnabled();
  await expect(page.getByRole("status")).toContainText("approved Government Entra account");
  expect(failures).toEqual([]);
  expect(await page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])))
    .not.toMatch(/accessToken|idToken|refreshToken/);
});

test("malformed responses and failed connections show no raw data or stale answer", async ({ page }) => {
  await prepare(page);
  await signIn(page);
  for (const kind of ["malformed", "connection"]) {
    await page.route("**/ask", (route) => kind === "malformed"
      ? route.fulfill({ contentType: "application/json", body: "private-backend-material" })
      : route.abort());
    await page.getByLabel("Your question").fill("Synthetic question");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByRole("alert")).not.toContainText("private-backend-material");
    await expect(page.locator("#result")).not.toBeVisible();
    await expect(page.getByRole("button", { name: "Ask question" })).toBeEnabled();
  }
});

const scopedSnapshot = {
  status: "ok", as_of_date: "2026-12-01",
  authorized_program_scope: ["DEMO-PROG-001"], schedule_impact_calculated: false,
};
const exposureEvidence = {
  ...scopedSnapshot, supplier_id: "DEMO-SUP-001", hypothetical_delay_days: 60,
  programs: [{
    program_id: "DEMO-PROG-001",
    exposed_part_count: 1, sole_source_part_count: 1, eol_part_count: 0,
    evidence: [{ part_number: "DEMO-PART-001", bom_id: "DEMO-BOM-001", sole_source: true, lifecycle_status: "Active" }],
  }],
};
const lifecycleEvidence = {
  ...scopedSnapshot, program_id: "DEMO-PROG-001", horizon_months: 18,
  horizon_end_date: "2028-06-01", unknown_eol_part_ids: [], already_eol_part_ids: [],
  parts: [{ part_number: "DEMO-PART-002", supplier_id: "DEMO-SUP-002", end_of_life_date: "2027-06-01" }],
};
const riskEvidence = {
  ...scopedSnapshot, supplier_id: "DEMO-SUP-001", risk_score_calculated: false,
  part_count: 1, sole_source_part_count: 1, eol_part_count: 0,
  open_po_count: 1, overdue_open_po_count: 0,
};

for (const scenario of [
  {
    name: "supplier dependency",
    evidence: exposureEvidence,
    answer: "DEMO-PROG-001 is exposed to DEMO-SUP-001 through sole-source part DEMO-PART-001.",
    supporting: "DEMO-PART-001 (sole-source)",
    limit: "60-day supplier delay is hypothetical, not a calculated program delay",
  },
  {
    name: "a recorded EOL date",
    evidence: lifecycleEvidence,
    answer: "DEMO-PART-002, a sole-source part on DEMO-PROG-001, has a recorded end-of-life date of 2027-06-01, within the requested 18-month window.",
    supporting: "DEMO-PART-002 from DEMO-SUP-002",
    limit: "Recorded end-of-life dates are not predictions",
  },
  {
    name: "supplier indicators without claiming to explain a score",
    evidence: riskEvidence,
    answer: "For DEMO-SUP-001, the recorded indicators are 1 sole-source part, 0 parts with EOL status, and 0 overdue open purchase orders.",
    supporting: "0 of 1 open purchase order is overdue",
    limit: "not a calculated risk score",
  },
  {
    name: "an unknown supplier or missing snapshot",
    evidence: { ...exposureEvidence, status: "no_matching_exposure", programs: [] },
    answer: "No matching dependency exposure to DEMO-SUP-001 was found in your authorized programs for this snapshot.",
    limit: "No match is not proof of no impact",
  },
  {
    name: "missing lifecycle data",
    evidence: { ...lifecycleEvidence, status: "no_snapshot_data", parts: [] },
    answer: "No lifecycle snapshot data was found for DEMO-PROG-001 on 2026-12-01, so an end-of-life assessment is unavailable.",
    limit: "finding no matches does not prove an absence of obsolescence risk",
  },
  {
    name: "unknown and already-past EOL dates separately from window matches",
    evidence: {
      ...lifecycleEvidence, status: "no_matching_obsolescence", parts: [],
      unknown_eol_part_ids: ["DEMO-PART-003"], already_eol_part_ids: ["DEMO-PART-004"],
    },
    answer: "No sole-source parts on DEMO-PROG-001 have recorded end-of-life dates within the requested 18-month window.",
    supporting: "End-of-life date unknown: DEMO-PART-003.",
    limit: "Missing dates are unknown",
  },
  {
    name: "no open POs without asserting on-time performance",
    evidence: { ...riskEvidence, open_po_count: 0 },
    answer: "For DEMO-SUP-001, the recorded indicators are 1 sole-source part, 0 parts with EOL status, and 0 overdue open purchase orders.",
    supporting: "No open purchase orders were found, so overdue performance cannot be assessed.",
    limit: "Purchase orders are supplier/part context, not program allocations",
  },
  {
    name: "no supplier-risk evidence without claiming no risk",
    evidence: {
      ...riskEvidence, status: "no_matching_evidence", part_count: 0,
      sole_source_part_count: 0, open_po_count: 0,
    },
    answer: "No matching evidence was found to assess DEMO-SUP-001's indicators within your authorized programs for this snapshot.",
    limit: "This is not proof of no risk",
  },
]) {
  test(`Answer explains ${scenario.name} before the technical evidence`, async ({ page }) => {
    const technical = "Synthetic snapshot 2026-12-01; authorized scope: DEMO-PROG-001\nTechnical counts and evidence.";
    await page.route("**/ask", (route) => route.fulfill({ json: {
      request_id: requestId, answer: technical, tool_result: scenario.evidence,
    } }));
    await prepare(page);
    await signIn(page);
    await page.getByLabel("Your question").fill("A complete synthetic question.");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#answer")).toHaveText(scenario.answer);
    await expect(page.locator("#answer-context")).toContainText("Synthetic snapshot: 2026-12-01");
    await expect(page.locator("#answer-limitations")).toContainText(scenario.limit);
    if (scenario.supporting) await expect(page.locator("#answer-facts")).toContainText(scenario.supporting);
    if (scenario.evidence.already_eol_part_ids?.length) {
      await expect(page.locator("#answer-facts")).toContainText("Already past recorded end of life at the snapshot (outside this window): DEMO-PART-004.");
    }
    await expect(page.locator("#technical-answer")).not.toBeVisible();
    await page.getByText("Technical summary", { exact: true }).click();
    await expect(page.locator("#technical-answer")).toHaveText(technical);
    await expect(page.locator("#evidence")).not.toBeVisible();
    await page.getByText("Source evidence", { exact: true }).click();
    await expect(page.locator("#evidence")).toHaveText(JSON.stringify(scenario.evidence, null, 2));
    await page.getByRole("button", { name: "Supplier delay", exact: true }).click();
    await expect(page.locator("#result")).not.toBeVisible();
    await expect(page.locator("#answer")).toHaveText("");
    await expect(page.locator("#answer-facts")).toHaveText("");
  });
}

const readyDemand = {
  program_id: "DEMO-PROG-001", part_number: "DEMO-PART-001", bom_id: "DEMO-BOM-001",
  demand_id: "DEMO-DEMAND-001", milestone_id: "DEMO-MILESTONE-001",
  required_quantity: 80, quantity_unit: "EA", reserved_on_hand_quantity: 20,
  allocated_po_quantity: 60, unallocated_quantity: 0,
  need_by_date: "2027-01-15", latest_material_ready_date: "2027-01-30", buffer_calendar_days: 15,
  baseline: {
    material_ready_date: "2026-12-31", days_after_need_by: 0, days_beyond_buffer: 0,
    buffer_remaining_days: 15, status: "on_time_for_material_need",
  },
  delayed: {
    material_ready_date: "2027-03-01", days_after_need_by: 45, days_beyond_buffer: 30,
    buffer_remaining_days: 0, status: "beyond_material_buffer",
  },
  additional_days_beyond_buffer: 30,
};

function materialAssessment(demand = readyDemand) {
  return {
    status: "ok", supplier_id: "DEMO-SUP-001", hypothetical_delay_days: 60,
    as_of_date: "2026-12-01", authorized_program_scope: ["DEMO-PROG-001"],
    calculation_version: "allocated-material-readiness-v1", schedule_impact_calculated: false,
    demands: [demand], missing_planning_dependencies: [],
  };
}

for (const scenario of [
  {
    name: "stock and PO allocations with days beyond buffer",
    assessment: materialAssessment(),
    summary: "30 calendar days beyond the latest material-readiness date",
    fact: "Reserved on-hand stock: 20 EA. Allocated incoming PO supply: 60 EA.",
  },
  {
    name: "buffer-absorbed material lateness",
    assessment: materialAssessment({
      ...readyDemand,
      delayed: {
        material_ready_date: "2027-01-30", days_after_need_by: 15, days_beyond_buffer: 0,
        buffer_remaining_days: 0, status: "within_material_buffer",
      },
      additional_days_beyond_buffer: 0,
    }),
    summary: "after its baseline need-by date, but within the 15-day material buffer",
    fact: "0 days beyond the latest material-readiness date",
  },
  {
    name: "allocated on-hand stock covering the demand",
    assessment: materialAssessment({
      ...readyDemand, reserved_on_hand_quantity: 80, allocated_po_quantity: 0,
      baseline: {
        material_ready_date: "2026-12-01", days_after_need_by: 0, days_beyond_buffer: 0,
        buffer_remaining_days: 15, status: "on_time_for_material_need",
      },
      delayed: {
        material_ready_date: "2026-12-01", days_after_need_by: 0, days_beyond_buffer: 0,
        buffer_remaining_days: 15, status: "on_time_for_material_need",
      },
      additional_days_beyond_buffer: 0,
    }),
    summary: "would meet its need-by date even with the 60-day supplier-delay scenario",
    fact: "Reserved on-hand stock: 80 EA",
  },
  {
    name: "insufficient allocated supply without a false zero delay",
    assessment: materialAssessment({
      ...readyDemand, allocated_po_quantity: 50, unallocated_quantity: 10,
      baseline: {
        material_ready_date: null, days_after_need_by: null, days_beyond_buffer: null,
        buffer_remaining_days: null, status: "insufficient_allocated_supply",
      },
      delayed: {
        material_ready_date: null, days_after_need_by: null, days_beyond_buffer: null,
        buffer_remaining_days: null, status: "insufficient_allocated_supply",
      },
      additional_days_beyond_buffer: null,
    }),
    summary: "10 EA without allocated supply",
    fact: "Material completion, lateness, and buffer sufficiency are unknown",
  },
  {
    name: "missing planning inputs",
    assessment: {
      ...materialAssessment(), status: "no_planning_data", demands: [],
      missing_planning_dependencies: [{ program_id: "DEMO-PROG-001", part_number: "DEMO-PART-001", bom_id: "DEMO-BOM-001" }],
    },
    summary: "Inventory coverage and buffer sufficiency cannot be determined",
    missing: "No planning data for DEMO-PROG-001 / DEMO-PART-001",
  },
]) {
  test(`Material readiness explains ${scenario.name} without claiming a program slip`, async ({ page }) => {
    let enriched = true;
    await page.route("**/ask", (route) => route.fulfill({ json: {
      request_id: requestId, answer: "Original exposure summary", tool_result: exposureEvidence,
      ...(enriched ? { material_readiness: scenario.assessment } : {}),
    } }));
    await prepare(page);
    await signIn(page);
    await page.getByRole("button", { name: "Supplier delay", exact: true }).click();
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#material-readiness")).toBeVisible();
    await expect(page.locator("#material-summary")).toContainText(scenario.summary);
    if (scenario.fact) await expect(page.locator("#material-cards")).toContainText(scenario.fact);
    if (scenario.missing) await expect(page.locator("#material-missing")).toContainText(scenario.missing);
    await expect(page.locator("#material-limitations")).toContainText("not a program delivery-slip forecast");
    await expect(page.locator("#answer-limitations")).not.toContainText("without inventory");
    await page.getByText("Source evidence", { exact: true }).click();
    await expect(page.locator("#evidence")).toContainText('"material_readiness"');
    await expect(page.locator("#evidence")).not.toContainText("DEMO-PROG-002");
    enriched = false;
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#material-notice")).toBeVisible();
    await expect(page.locator("#material-readiness")).not.toBeVisible();
    await expect(page.locator("#material-cards")).toHaveText("");
  });
}

test("inconsistent or unauthorized material enrichment is not displayed", async ({ page }) => {
  await prepare(page);
  await signIn(page);
  for (const assessment of [
    { ...materialAssessment(), supplier_id: "DEMO-SUP-999" },
    materialAssessment({ ...readyDemand, program_id: "DEMO-PROG-002" }),
    { ...materialAssessment(), calculation_version: "unrecognized" },
    materialAssessment({ ...readyDemand, delayed: { ...readyDemand.delayed, status: "on_time_for_material_need" } }),
    materialAssessment({ ...readyDemand, additional_days_beyond_buffer: 0 }),
  ]) {
    await page.route("**/ask", (route) => route.fulfill({ json: {
      request_id: requestId, answer: "Exposure", tool_result: exposureEvidence,
      material_readiness: assessment,
    } }));
    await page.getByRole("button", { name: "Supplier delay", exact: true }).click();
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.getByRole("alert")).toContainText("unexpected response");
    await expect(page.locator("#result")).not.toBeVisible();
    await expect(page.locator("#material-cards")).toHaveText("");
  }
});

test("a broad supply question uses the visible snapshot and renders an overview without quantities", async ({ page }) => {
  let submitted;
  await page.route("**/ask", (route) => {
    submitted = route.request().postDataJSON();
    return route.fulfill({ json: {
      request_id: requestId, status: "answered", snapshot_date: "2026-12-01",
      answer: "Your supply dependency overview includes 1 supplier and 1 distinct part.",
      tool_result: {
        ...scopedSnapshot, overview_type: "supply_dependency_overview",
        supplier_count: 1, part_count: 1, dependency_count: 1, open_po_count: 1,
        sole_source_part_count: 1, eol_part_count: 0,
        suppliers: [{ supplier_id: "DEMO-SUP-001", part_ids: ["DEMO-PART-001"] }],
      },
    } });
  });
  await prepare(page, { assisted: true });
  await signIn(page);
  await expect(page.getByLabel("Snapshot date")).toHaveValue("2026-12-01");
  await page.getByLabel("Your question").fill("What can you tell me about our supplies?");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#answer")).toContainText("1 supplier");
  await expect(page.locator("#answer-facts")).toContainText("DEMO-SUP-001: DEMO-PART-001");
  await expect(page.locator("#answer-limitations")).toContainText("not an inventory balance");
  await expect(page.locator("#material-readiness")).not.toBeVisible();
  expect(submitted).toEqual({
    question: "What can you tell me about our supplies?",
    snapshot_date: "2026-12-01", clarification_context: [],
  });
});

test("clarification replies carry bounded context and completed answers start a new question", async ({ page }) => {
  const requests = [];
  const clarification = "Which supplier should I examine? Enter its ID, such as DEMO-SUP-001.";
  await page.route("**/ask", (route) => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: requests.length === 1 ? {
      request_id: requestId, status: "clarification", answer: clarification,
      snapshot_date: "2026-12-01", tool_result: null,
    } : {
      request_id: requestId, status: "answered", answer: "Recorded supplier indicators.",
      snapshot_date: "2026-12-01", tool_result: riskEvidence,
    } });
  });
  await prepare(page, { assisted: true });
  await signIn(page);
  await page.getByLabel("Your question").fill("What are our supplier indicators?");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#clarification-answer")).toHaveText(clarification);
  await expect(page.getByRole("alert")).not.toBeVisible();
  await expect(page.locator("#result")).not.toBeVisible();
  await page.getByLabel("Your question").fill("DEMO-SUP-001");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#answer")).toContainText("DEMO-SUP-001");
  expect(requests[1].clarification_context).toEqual([
    { role: "user", content: "What are our supplier indicators?" },
    { role: "assistant", content: clarification },
  ]);
  await page.getByLabel("Your question").fill("What are our supplier indicators?");
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.locator("#answer")).toBeVisible();
  expect(requests[2].clarification_context).toEqual([]);
});

test("new questions, example selection, and snapshot changes discard clarification context", async ({ page }) => {
  const requests = [];
  await page.route("**/ask", (route) => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: {
      request_id: requestId, status: "clarification", answer: "Which supplier?",
      tool_result: null, snapshot_date: requests.at(-1).snapshot_date,
    } });
  });
  await prepare(page, { assisted: true });
  await signIn(page);
  for (const reset of ["new", "example", "snapshot"]) {
    await page.getByLabel("Your question").fill("Show supplier indicators");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#clarification")).toBeVisible();
    if (reset === "new") await page.getByRole("button", { name: "Start a new question" }).click();
    if (reset === "example") await page.getByRole("button", { name: "Supply overview", exact: true }).click();
    if (reset === "snapshot") await page.getByLabel("Snapshot date").fill("2026-11-01");
    await expect(page.locator("#clarification")).not.toBeVisible();
    await page.getByLabel("Your question").fill("A new supply question");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#clarification")).toBeVisible();
    expect(requests.at(-1).clarification_context).toEqual([]);
  }
  await page.getByRole("button", { name: "Supplier delay", exact: true }).click();
  await expect(page.getByLabel("Your question")).toHaveValue(/2026-11-01/);
});

test("unsupported requests and legacy missing-tool responses show guidance rather than outage errors", async ({ page }) => {
  for (const [assisted, status] of [[true, "unsupported"], [false, "clarification"]]) {
    await page.route("**/ask", (route) => route.fulfill({ json: {
      request_id: requestId, status, tool_result: null,
      answer: "I can help with supplier dependencies and recorded indicators, but not delivery forecasts.",
    } }));
    await prepare(page, { assisted });
    await signIn(page);
    await page.getByLabel("Your question").fill("Predict our deliveries");
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#clarification-answer")).toContainText("not delivery forecasts");
    await expect(page.getByRole("alert")).not.toBeVisible();
    await expect(page.locator("#result")).not.toBeVisible();
  }
});
