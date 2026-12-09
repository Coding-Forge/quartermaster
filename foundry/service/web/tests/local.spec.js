import { expect, test } from "@playwright/test";

test("local native session drives all three real UI paths without sending Entra tokens to the browser", async ({ page }) => {
  const requests = [];
  const responses = [];
  page.on("request", (request) => requests.push(request));
  page.on("response", (response) => responses.push(response));
  await page.goto("http://127.0.0.1:8767");
  await expect(page.locator("#connection-mode")).toContainText("existing hosted API");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeEnabled();
  for (const [label, tool] of [
    ["Supplier delay", "get_program_exposure"],
    ["Sole-source EOL", "get_obsolescence_exposure"],
    ["Supplier indicators", "get_supplier_risk_drivers"],
  ]) {
    await page.getByRole("button", { name: label, exact: true }).click();
    await page.getByRole("button", { name: "Ask question" }).click();
    await expect(page.locator("#answer")).toContainText(tool);
    await page.getByText("Source evidence", { exact: true }).click();
    await expect(page.locator("#evidence")).toContainText("DEMO-PROG-001");
    await expect(page.locator("#evidence")).not.toContainText("DEMO-PROG-002");
  }
  const asks = requests.filter((request) => request.url().endsWith("/ask"));
  expect(asks).toHaveLength(3);
  for (const request of asks) {
    expect(request.headers().authorization).toBeUndefined();
    expect(request.headers()["x-quartermaster-local"]).toBe("1");
    expect(Object.keys(request.postDataJSON())).toEqual(["question"]);
  }
  for (const response of responses.filter((response) =>
    response.url().includes("/local-session") || response.url().endsWith("/ask"))) {
    expect(await response.text()).not.toContain("synthetic-native-token-only-in-python");
  }
  expect(await page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage), document.cookie])))
    .not.toMatch(/synthetic-native-token|quartermaster_local/);
  await page.reload();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeEnabled();
  await page.getByRole("button", { name: "Clear session" }).click();
  await expect(page.getByRole("button", { name: "Ask question" })).toBeDisabled();
  const session = await page.request.get("http://127.0.0.1:8767/local-session");
  expect(await session.json()).toEqual({ authenticated: false });
});
