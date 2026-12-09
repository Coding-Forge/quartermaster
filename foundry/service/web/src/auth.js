import { BrowserCacheLocation, PublicClientApplication } from "@azure/msal-browser";

async function localAuth() {
  const requestOptions = {
    credentials: "same-origin",
    headers: { "X-Quartermaster-Local": "1" },
  };
  async function session(path = "", method = "GET") {
    const response = await fetch(`/local-session${path}`, {
      ...requestOptions, method, cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(310000),
    });
    if (!response.ok) throw new Error("Local session request failed.");
    return response.json();
  }
  const status = await session();
  return {
    requestOptions,
    signedIn: status.authenticated === true,
    signInError: "Sign-in was not completed. Finish the Government browser sign-in using the approved native pilot client.",
    async signIn() {
      if (!(await session("/login", "POST")).authenticated) throw new Error("Sign-in required.");
    },
    async token() {
      if (!(await session()).authenticated) throw new Error("Sign-in required.");
      return null;
    },
    async clear() {
      await session("/logout", "POST");
    },
  };
}

export async function createAuth(config) {
  if (config.mode === "local-pilot") return localAuth();
  const client = new PublicClientApplication({
    auth: {
      clientId: config.client_id,
      authority: `https://login.microsoftonline.us/${config.tenant_id}`,
      redirectUri: `${window.location.origin}/auth/redirect`,
    },
    cache: { cacheLocation: BrowserCacheLocation.MemoryStorage },
    system: { loggerOptions: { loggerCallback: () => {}, piiLoggingEnabled: false } },
  });
  await client.initialize();
  let account = null;
  const scopes = [config.api_scope];
  return {
    async signIn() {
      const result = await client.loginPopup({ scopes, prompt: "select_account" });
      if (!result.account) throw new Error("No account returned.");
      account = result.account;
    },
    async token() {
      if (!account) throw new Error("Sign in required.");
      const result = await client.acquireTokenSilent({ scopes, account });
      if (!result.accessToken) throw new Error("No access token returned.");
      return result.accessToken;
    },
    async clear() {
      account = null;
      await client.clearCache();
    },
  };
}
