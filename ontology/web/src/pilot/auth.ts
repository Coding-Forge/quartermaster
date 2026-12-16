import { BrowserCacheLocation, EventType, PublicClientApplication } from "@azure/msal-browser";
import type { AccountInfo } from "@azure/msal-browser";
import type { WebConfig } from "./api";

export class SessionChanged extends Error {
  constructor() { super("Session or access changed. Workspace data and unsaved changes were cleared."); }
}

export async function createAuth(config: WebConfig, invalidate: () => void) {
  const client = new PublicClientApplication({
    auth: { clientId: config.client_id, authority: config.authority, redirectUri: config.redirect_uri },
    cache: { cacheLocation: BrowserCacheLocation.MemoryStorage },
    system: { loggerOptions: { loggerCallback: () => {}, piiLoggingEnabled: false } },
  });
  await client.initialize();
  let account: AccountInfo | null = null;
  let expires = 0;
  let epoch = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const clearReferences = () => { epoch++; account = null; expires = 0; clearTimeout(timer); };
  const changed = () => { clearReferences(); invalidate(); };
  const eventId = client.addEventCallback(event => {
    if (account && (event.eventType === EventType.LOGOUT_START || event.eventType === EventType.ACTIVE_ACCOUNT_CHANGED)) changed();
  });
  function remember(expiry: Date | null) {
    if (!expiry || expiry.getTime() <= Date.now()) throw new SessionChanged();
    expires = expiry.getTime();
    clearTimeout(timer);
    timer = setTimeout(changed, Math.min(expires - Date.now(), 2_147_483_647));
  }
  return {
    async signIn() {
      const capturedEpoch = epoch;
      const result = await client.loginPopup({ scopes: [config.api_scope], prompt: "select_account" });
      if (capturedEpoch !== epoch) { await client.clearCache(); throw new SessionChanged(); }
      if (!result.account || !result.accessToken || result.accessToken.length > 16_384) throw new SessionChanged();
      client.setActiveAccount(result.account);
      account = result.account;
      remember(result.expiresOn);
    },
    async token() {
      const captured = account;
      const active = client.getActiveAccount();
      if (!captured || Date.now() >= expires || active?.homeAccountId !== captured.homeAccountId ||
        active?.tenantId !== captured.tenantId || active?.localAccountId !== captured.localAccountId) {
        changed();
        throw new SessionChanged();
      }
      try {
        // Never pop up during an API operation or retain a queued write.
        const result = await client.acquireTokenSilent({ account: captured, scopes: [config.api_scope] });
        if (account !== captured || !result.accessToken || result.accessToken.length > 16_384 || result.account?.homeAccountId !== captured.homeAccountId ||
          result.account?.tenantId !== captured.tenantId || result.account?.localAccountId !== captured.localAccountId) throw new SessionChanged();
        remember(result.expiresOn);
        return result.accessToken;
      } catch {
        changed();
        throw new SessionChanged();
      }
    },
    clear() { clearReferences(); void client.clearCache(); },
    prepareSignOut() {
      const previous = account;
      clearReferences();
      const cleared = client.clearCache();
      return async () => {
        try {
          await cleared;
          await client.logoutPopup({ account: previous, postLogoutRedirectUri: window.location.origin });
        } finally { await client.clearCache(); }
      };
    },
    dispose() {
      clearReferences();
      if (eventId) client.removeEventCallback(eventId);
      void client.clearCache();
    },
  };
}
export type PilotAuth = Awaited<ReturnType<typeof createAuth>>;
