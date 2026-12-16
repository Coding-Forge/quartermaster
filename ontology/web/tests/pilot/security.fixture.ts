// Independent literal §18.6 oracle, not imported from the application.
export const MAIN_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; connect-src 'self' https://login.microsoftonline.us; frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'";
export const BRIDGE_CSP = MAIN_CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'");
export const builtOrigin = "https://127.0.0.1:18773";
