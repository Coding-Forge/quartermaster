import { expect, test } from "@playwright/test";
import { fileURLToPath } from "node:url";

const assets = new URL("../../../../docs/assets/", import.meta.url);
const scope = {
  status: "ok", as_of_date: "2026-12-01",
  authorized_program_scope: ["DEMO-PROG-001"], schedule_impact_calculated: false,
};
const exposure = {
  ...scope, supplier_id: "DEMO-SUP-001", hypothetical_delay_days: 60,
  programs: [{
    program_id: "DEMO-PROG-001", exposed_part_count: 1,
    sole_source_part_count: 1, eol_part_count: 0,
    evidence: [{
      part_number: "DEMO-PART-001", bom_id: "DEMO-BOM-001",
      sole_source: true, lifecycle_status: "Active",
    }],
  }],
};
const material = {
  ...scope, supplier_id: "DEMO-SUP-001", hypothetical_delay_days: 60,
  calculation_version: "allocated-material-readiness-v1",
  demands: [{
    program_id: "DEMO-PROG-001", part_number: "DEMO-PART-001", bom_id: "DEMO-BOM-001",
    demand_id: "DEMO-DEMAND-001", milestone_id: "DEMO-MILESTONE-001",
    required_quantity: 80, quantity_unit: "EA", reserved_on_hand_quantity: 20,
    allocated_po_quantity: 60, unallocated_quantity: 0,
    need_by_date: "2027-01-15", latest_material_ready_date: "2027-01-30",
    buffer_calendar_days: 15,
    baseline: {
      material_ready_date: "2026-12-31", days_after_need_by: 0,
      days_beyond_buffer: 0, buffer_remaining_days: 15, status: "on_time_for_material_need",
    },
    delayed: {
      material_ready_date: "2027-03-01", days_after_need_by: 45,
      days_beyond_buffer: 30, buffer_remaining_days: 0, status: "beyond_material_buffer",
    },
    additional_days_beyond_buffer: 30,
  }],
  missing_planning_dependencies: [],
};
const lifecycle = {
  ...scope, program_id: "DEMO-PROG-001", horizon_months: 18,
  horizon_end_date: "2028-06-01", unknown_eol_part_ids: [], already_eol_part_ids: [],
  parts: [{
    part_number: "DEMO-PART-002", supplier_id: "DEMO-SUP-002",
    end_of_life_date: "2027-06-01",
  }],
};
const indicators = {
  ...scope, supplier_id: "DEMO-SUP-001", risk_score_calculated: false,
  part_count: 1, sole_source_part_count: 1, eol_part_count: 0,
  open_po_count: 1, overdue_open_po_count: 0,
};

test("record a synthetic walkthrough of the real application UI", async ({ browser }, testInfo) => {
  test.setTimeout(90000);
  const context = await browser.newContext({
    baseURL: "http://127.0.0.1:8765",
    viewport: { width: 1440, height: 1100 },
    reducedMotion: "reduce",
    recordVideo: { dir: testInfo.outputPath("recording"), size: { width: 1440, height: 1100 } },
  });
  const page = await context.newPage();
  const video = page.video();
  const failures = [];
  const questions = [];
  page.on("pageerror", (error) => failures.push(error.message));
  await page.route("**/*", (route) => {
    if (new URL(route.request().url()).origin !== "http://127.0.0.1:8765") return route.abort();
    return route.continue();
  });
  await page.route("**/web-config", (route) => route.fulfill({ json: {
    enabled: true,
    tenant_id: "11111111-1111-4111-8111-111111111111",
    client_id: "33333333-3333-4333-8333-333333333333",
    api_scope: "api://22222222-2222-4222-8222-222222222222/access_as_user",
  } }));
  await page.route("**/assets/auth.js", (route) => route.fulfill({
    contentType: "text/javascript",
    body: `export async function createAuth() {
      return {
        async signIn() {},
        async token() { return "synthetic-recording-token"; },
        async clear() {}
      };
    }`,
  }));
  await page.route("**/assets/styles.css", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, body: `${await response.text()}
      body { padding-bottom: 65px; }
      .recording-notice {
        position: fixed; bottom: 0; inset-inline: 0; z-index: 20;
        background: #102c37; color: #fff; padding: 14px 24px;
        text-align: center; font: 600 15px system-ui; border-top: 3px solid #85e1cb;
      }` });
  });
  await page.route("**/ask", async (route) => {
    const { question } = route.request().postDataJSON();
    questions.push(question);
    const isExposure = question.includes("slips 60 days");
    const isLifecycle = question.includes("end of life");
    const isIndicators = question.includes("risk as of");
    expect(isExposure || isLifecycle || isIndicators).toBe(true);
    await route.fulfill({ json: {
      request_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      answer: isExposure ? "Synthetic supplier-dependency evidence; program schedule impact is not calculated."
        : isLifecycle ? "Recorded synthetic EOL dates, not predictions."
          : "Recorded synthetic supplier indicators; no composite risk score is calculated.",
      tool_result: isExposure ? exposure : isLifecycle ? lifecycle : indicators,
      ...(isExposure ? { material_readiness: material } : {}),
    } });
  });

  try {
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeEnabled();
    await page.evaluate(() => {
      const notice = document.createElement("aside");
      notice.className = "recording-notice";
      notice.textContent = "RECORDED UI WALKTHROUGH | SYNTHETIC FIXTURES | SIMULATED SIGN-IN | NO LIVE BACKEND";
      document.body.append(notice);
    });
    // Pauses intentionally give viewers time to read each recorded scene.
    await page.waitForTimeout(2500);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await page.locator("#identity").evaluate((node) => { node.textContent = "Demo session (simulated)"; });
    await page.getByRole("button", { name: "Supplier delay", exact: true }).click();
    await page.getByLabel("Your question").scrollIntoViewIfNeeded();
    await page.waitForTimeout(3500);
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#material-summary")).toContainText("30 calendar days beyond");
    await page.locator("#result").scrollIntoViewIfNeeded();
    await page.waitForTimeout(3500);
    await page.locator("#material-readiness").scrollIntoViewIfNeeded();
    await expect(page.locator("#material-cards")).toContainText("20 EA");
    await page.screenshot({ path: fileURLToPath(new URL("quartermaster-demo-poster.png", assets)) });
    await page.waitForTimeout(6000);
    await page.getByText("Source evidence", { exact: true }).click();
    await page.locator("#evidence").scrollIntoViewIfNeeded();
    await expect(page.locator("#evidence")).toContainText('"material_readiness"');
    await page.waitForTimeout(3500);

    for (const [label, expected] of [
      ["Sole-source EOL", "2027-06-01"],
      ["Supplier indicators", "not a calculated risk score"],
    ]) {
      await page.getByRole("button", { name: label, exact: true }).click();
      await page.getByLabel("Your question").scrollIntoViewIfNeeded();
      await page.waitForTimeout(2000);
      await page.getByRole("button", { name: "Ask question" }).click();
      await page.locator("#result").scrollIntoViewIfNeeded();
      await expect(page.locator("#result")).toContainText(expected);
      await page.waitForTimeout(5000);
    }
    expect(questions).toHaveLength(3);
    expect(failures).toEqual([]);
  } finally {
    await context.close();
  }
  await video.saveAs(fileURLToPath(new URL("quartermaster-demo.webm", assets)));
});
