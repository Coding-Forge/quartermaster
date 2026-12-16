import { test, expect } from "@playwright/test";
import type { BrowserContext, Page } from "@playwright/test";
import { PilotFixture, api, catalogId, config, head, original, version } from "./fixture";
import { MAIN_CSP, BRIDGE_CSP, builtOrigin } from "./security.fixture";
import { SYNTHETIC_TOKEN } from "./msal.fixture";

const gov = "https://login.microsoftonline.us";
const oid = "00000000-0000-4000-8000-000000000099";
const encode = (value: unknown) => Buffer.from(JSON.stringify(value)).toString("base64url");
const clientInfo = encode({ uid: oid, utid: config.tenant_id });

// Only explicit OAuth endpoints are fulfilled in memory. All other non-loopback
// requests fail the test AND are aborted before any network connection.
async function install(context: BrowserContext) {
  const pilot = new PilotFixture();
  pilot.config = { ...config, redirect_uri: `${builtOrigin}/auth/redirect` };
  const forbidden: string[] = [], oauth: { method: string; url: string; body: string | null }[] = [];
  let nonce = "";
  await context.routeWebSocket("**/*", socket => { forbidden.push(socket.url()); socket.close(); });
  await context.route("**/*", async route => {
    const request = route.request(), url = new URL(request.url());
    if (url.origin === builtOrigin) {
      if (url.pathname.startsWith(api + "/")) return pilot.respond(route);
      if (url.pathname === "/" || url.pathname === "/auth/redirect" || url.pathname === "/favicon.ico" ||
          /^\/assets\/[\w.-]+\.(js|css)$/.test(url.pathname)) return route.continue();
    } else if (url.origin === gov) {
      oauth.push({ method: request.method(), url: url.href, body: request.postData() });
      if (url.pathname === "/common/discovery/instance") return route.fulfill({ json: {
        tenant_discovery_endpoint: `${gov}/${config.tenant_id}/v2.0/.well-known/openid-configuration`,
        metadata: [{ preferred_network: "login.microsoftonline.us", preferred_cache: "login.microsoftonline.us",
          aliases: ["login.microsoftonline.us"] }],
      } });
      if (url.pathname === `/${config.tenant_id}/v2.0/.well-known/openid-configuration`)
        return route.fulfill({ json: {
          authorization_endpoint: `${gov}/${config.tenant_id}/oauth2/v2.0/authorize`,
          token_endpoint: `${gov}/${config.tenant_id}/oauth2/v2.0/token`,
          end_session_endpoint: `${gov}/${config.tenant_id}/oauth2/v2.0/logout`,
          issuer: `${gov}/${config.tenant_id}/v2.0`,
          jwks_uri: `${gov}/${config.tenant_id}/discovery/v2.0/keys`,
          response_types_supported: ["code"], subject_types_supported: ["pairwise"],
          id_token_signing_alg_values_supported: ["RS256"],
        } });
      if (url.pathname === `/${config.tenant_id}/oauth2/v2.0/authorize`) {
        nonce = url.searchParams.get("nonce") ?? "";
        const fragment = new URLSearchParams({ code: "synthetic-browser-code", state: url.searchParams.get("state") ?? "",
          client_info: clientInfo });
        return route.fulfill({ status: 302, headers: {
          Location: `${builtOrigin}/auth/redirect#${fragment}`,
        } });
      }
      if (url.pathname === `/${config.tenant_id}/oauth2/v2.0/token` && request.method() === "POST") {
        const now = Math.floor(Date.now() / 1000);
        // Deliberately non-verifiable synthetic ID token; this tests MSAL's
        // browser protocol/bundle compatibility, NOT identity verification.
        const idToken = `${encode({ alg: "RS256", typ: "JWT" })}.${encode({
          aud: config.client_id, iss: `${gov}/${config.tenant_id}/v2.0`, tid: config.tenant_id,
          oid, sub: "synthetic-person", nonce, iat: now, nbf: now, exp: now + 3600,
          preferred_username: "synthetic@example.invalid", ver: "2.0",
        })}.not-a-signature`;
        return route.fulfill({ json: { token_type: "Bearer", scope: config.api_scope,
          expires_in: 3600, ext_expires_in: 3600, access_token: SYNTHETIC_TOKEN,
          id_token: idToken, client_info: clientInfo } });
      }
    }
    forbidden.push(`${url.origin}${url.pathname}`);
    return route.abort("blockedbyclient");
  });
  return { pilot, forbidden, oauth };
}
async function observeCsp(page: Page) {
  await page.addInitScript(() => {
    (window as any).__cspViolations = [];
    document.addEventListener("securitypolicyviolation", event => {
      (window as any).__cspViolations.push({ directive: event.violatedDirective, blocked: event.blockedURI });
    });
  });
}
function assertHeaders(headers: Record<string, string>, bridge: boolean) {
  expect(headers["content-security-policy"]).toBe(bridge ? BRIDGE_CSP : MAIN_CSP);
  expect(headers["x-frame-options"]).toBe(bridge ? "SAMEORIGIN" : "DENY");
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["referrer-policy"]).toBe("no-referrer");
  expect(headers["cache-control"]).toBe("no-store");
  expect(headers["strict-transport-security"]).toContain("max-age=");
  expect(headers["access-control-allow-origin"]).toBeUndefined();
  expect(headers["cross-origin-opener-policy"]).toBeUndefined();
}

test("actual production bundle uses real MSAL PKCE/bridge and renders the diagram under exact main/bridge CSP", async ({ context, page, request }) => {
  const fixture = await install(context);
  await observeCsp(page);
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  const response = await page.goto("/");
  assertHeaders(response!.headers(), false);
  await expect(page.getByRole("button", { name: "Sign in with Government Entra", exact: true })).toBeVisible();
  const popupPromise = page.waitForEvent("popup");
  const bridgeResponse = context.waitForEvent("response",
    response => response.url().startsWith(`${builtOrigin}/auth/redirect`));
  await page.getByRole("button", { name: "Sign in with Government Entra", exact: true }).click();
  await popupPromise;
  const bridge = await bridgeResponse;
  assertHeaders(bridge.headers(), true);
  await expect(page.getByLabel("Catalog", { exact: true })).toBeEnabled();
  await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
  await page.getByLabel("Version", { exact: true }).selectOption(version);
  await expect(page.getByRole("heading", { name: original.name, exact: true })).toBeVisible();
  const diagram = page.locator(".react-flow");
  await expect(diagram).toBeVisible();
  await expect(diagram.locator(".react-flow__node")).toHaveCount(original.entity_types.length);
  await expect(diagram.locator(".react-flow__edge")).toHaveCount(original.relationship_types.length);
  await page.getByRole("button", { name: /expand.*map/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__cspViolations)).toEqual([]);
  expect(errors).toEqual([]);
  expect(fixture.forbidden).toEqual([]);
  const authorize = fixture.oauth.find(call => new URL(call.url).pathname.endsWith("/authorize"));
  expect(authorize).toBeDefined();
  const parameters = new URL(authorize!.url).searchParams;
  expect(parameters.get("response_type")).toBe("code");
  expect(parameters.get("code_challenge_method")).toBe("S256");
  expect(parameters.get("code_challenge")).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(parameters.get("redirect_uri")).toBe(`${builtOrigin}/auth/redirect`);
  expect(parameters.get("scope")!.split(" ")).toContain(config.api_scope);
  const exchange = fixture.oauth.find(call => new URL(call.url).pathname.endsWith("/token"));
  expect(new URLSearchParams(exchange!.body!).get("code_verifier")).toMatch(/^[A-Za-z0-9._~-]{43,128}$/);
  expect(fixture.pilot.calls.find(call => call.path === head)?.headers.authorization).toBe(`Bearer ${SYNTHETIC_TOKEN}`);
  for (const call of fixture.pilot.calls) expect(call.headers["x-demo-actor"]).toBeUndefined();
  const persistent = await page.evaluate(() => JSON.stringify({ local: { ...localStorage }, session: { ...sessionStorage } }));
  expect(persistent).not.toContain(SYNTHETIC_TOKEN);
  expect(persistent).not.toContain("not-a-signature");
  for (const path of ["/src/pilot/main.tsx", "/tests/pilot/msal.fixture.ts", "/contracts/catalog.schema.json",
    "/ontology-pilot/v1/not-a-route", "/service-worker.js"]) {
    expect((await request.get(path)).status()).toBe(404);
  }
});

test("actual redirect bridge has its narrow policy and no inline scripts or source fallback", async ({ page, context }) => {
  const fixture = await install(context);
  await observeCsp(page);
  const response = await page.goto("/auth/redirect");
  assertHeaders(response!.headers(), true);
  expect(await page.locator("script:not([src])").count()).toBe(0);
  expect(await page.locator('script[src^="/assets/"]').count()).toBeGreaterThan(0);
  expect(await page.evaluate(() => (window as any).__cspViolations)).toEqual([]);
  expect(fixture.forbidden).toEqual([]);
});

for (const operation of ["read", "mutation-success"] as const) {
  test(`actual production bundle rejects rounded raw revision on ${operation} under CSP with real MSAL`, async ({ page, context }) => {
    const fixture = await install(context);
    await observeCsp(page);
    await page.goto("/");
    await page.getByRole("button", { name: "Sign in with Government Entra", exact: true }).click();
    await expect(page.getByLabel("Catalog", { exact: true })).toBeEnabled();
    if (operation === "read") fixture.pilot.once("GET", head,
      { data: fixture.pilot.record("draft", 2), rawRevision: "2.0000000000000001", escapeRevisionKey: true });
    await page.getByLabel("Catalog", { exact: true }).selectOption(catalogId);
    await page.getByLabel("Version", { exact: true }).selectOption(version);
    if (operation === "read") {
      await expect(page.getByRole("alert")).toBeVisible();
      await expect(page.getByRole("heading", { name: original.name, exact: true })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Edit draft", exact: true })).toHaveCount(0);
      expect(fixture.pilot.writes()).toHaveLength(0);
    } else {
      await page.getByRole("button", { name: "Edit draft", exact: true }).click();
      await page.getByRole("form", { name: "Draft editor" }).getByLabel("Catalog name", { exact: true }).fill("Unconfirmed synthetic edit");
      fixture.pilot.once("PUT", head, { data: fixture.pilot.record("draft", 2), rawRevision: "2.0000000000000001" });
      await page.getByRole("button", { name: "Save draft", exact: true }).click();
      await expect(page.getByRole("alert")).toContainText("Outcome unknown");
      await expect(page.getByRole("button", { name: "Save draft", exact: true })).toBeDisabled();
      await expect(page.getByRole("button", { name: "Read current record and history", exact: true })).toBeEnabled();
      await expect(page.getByRole("status")).not.toContainText(/\bsaved\b|revision 2/i);
      expect(fixture.pilot.writes()).toHaveLength(1);
    }
    expect(await page.evaluate(() => (window as any).__cspViolations)).toEqual([]);
    expect(fixture.forbidden).toEqual([]);
  });
}
