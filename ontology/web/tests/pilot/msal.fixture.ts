// This module is aliased ONLY by server.mjs, never by a production build.
// Structurally JWT-shaped but deliberately invalid; never a usable credential.
// Encode explicit synthetic fields at runtime, never embed an encoded token.
function fixtureSegment(value: Record<string, string>) {
  return btoa(JSON.stringify(value)).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}
const syntheticHeader = { alg: "RS256", typ: "JWT" };
const syntheticClaims = { sub: "synthetic-only", scp: "access_as_user" };
export const SYNTHETIC_TOKEN = [
  fixtureSegment(syntheticHeader), fixtureSegment(syntheticClaims), "not-a-signature",
].join(".");
export const BrowserCacheLocation = { MemoryStorage: "memoryStorage" };
export const EventType = {
  LOGOUT_START: "logout-start",
  ACTIVE_ACCOUNT_CHANGED: "active-account-changed",
};
const account = { homeAccountId: "synthetic-only", localAccountId: "synthetic-only" };

export class PublicClientApplication {
  active: typeof account | null = null;
  callbacks = new Map<string, (event: { eventType: string }) => void>();
  constructor(config: unknown) {
    const audit = window as any;
    audit.__msalCalls ??= [];
    audit.__msalCalls.push({ operation: "construct", config });
    window.addEventListener("pilot-test-account-change", () => {
      this.active = null;
      this.callbacks.forEach(callback => callback({ eventType: EventType.ACTIVE_ACCOUNT_CHANGED }));
    });
  }
  async initialize() {}
  addEventCallback(callback: (event: { eventType: string }) => void) {
    this.callbacks.set("synthetic-callback", callback);
    return "synthetic-callback";
  }
  removeEventCallback(id: string) { this.callbacks.delete(id); }
  async loginPopup(options: unknown) {
    (window as any).__msalCalls.push({ operation: "login", options });
    // Account-only success deliberately cannot constitute an authenticated session.
    return { account, accessToken: (window as any).__accountOnly ? "" : SYNTHETIC_TOKEN,
      expiresOn: new Date(Date.now() + 3_600_000) };
  }
  setActiveAccount(value: typeof account) { this.active = value; }
  getActiveAccount() { return this.active; }
  async acquireTokenSilent(options: unknown) {
    (window as any).__msalCalls.push({ operation: "token", options });
    return { account: this.active, accessToken: SYNTHETIC_TOKEN,
      expiresOn: new Date(Date.now() + 3_600_000) };
  }
  async logoutPopup() {
    (window as any).__msalCalls.push({ operation: "logout" });
    this.active = null;
    if ((window as any).__logoutFailure) throw new Error("synthetic logout failure");
  }
  async clearCache() { this.active = null; }
}
