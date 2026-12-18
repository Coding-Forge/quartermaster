// Behavioral test composition only: actual managed entry/client/components;
// MSAL is substituted and the real client has a test-only settlement observer.
// This is not a deployed build or authentication test.
// No backend or network data service runs; Playwright intercepts every API call.
import { build } from "vite";
import { createServer } from "node:https";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

if (!process.env.ONTOLOGY_MANAGED_BUILD_ID ||
    !process.env.ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT) {
  throw new Error("Executor must supply reviewed managed build ID and backend wire fingerprint");
}
const temporary = mkdtempSync(join(tmpdir(), "managed-behavioral-browser-"));
process.once("exit", () => rmSync(temporary, { recursive: true, force: true }));
const output = join(temporary, "assets-build");
await build({
  configFile: fileURLToPath(new URL("../../vite.managed.config.ts", import.meta.url)),
  logLevel: "error",
  plugins: [{
    name: "test-only-managed-client-settlement-observer",
    enforce: "pre",
    resolveId(source, importer) {
      if (source === "./api" &&
          importer === fileURLToPath(new URL("../../src/managed/main.tsx", import.meta.url))) {
        return fileURLToPath(new URL("./client-observer.fixture.ts", import.meta.url));
      }
      return null;
    },
  }],
  resolve: {
    alias: [{
      find: /^@azure\/msal-browser$/,
      replacement: fileURLToPath(new URL("../pilot/msal.fixture.ts", import.meta.url)),
    }],
  },
  build: { outDir: output, emptyOutDir: true },
});
const manifest = JSON.parse(readFileSync(join(output, "managed-build.json"), "utf8"));
if (manifest.build_id !== process.env.ONTOLOGY_MANAGED_BUILD_ID ||
    manifest.contract_fingerprint !== process.env.ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT ||
    manifest.mode !== "source-backed-managed" || manifest.contract !== "ontology-managed-records-v1") {
  throw new Error("Managed behavioral asset pins do not match executor inputs");
}
const files = new Map();
for (const [name, digest] of Object.entries(manifest.assets)) {
  if (!/^(?:index\.html|auth\/redirect\.html|assets\/[\w.-]+\.(?:js|css|svg|woff2|ico))$/.test(name))
    throw new Error("Unexpected managed test asset");
  const bytes = readFileSync(join(output, name));
  if (createHash("sha256").update(bytes).digest("hex") !== digest)
    throw new Error("Managed test asset bytes changed");
  const extension = name.split(".").at(-1);
  const type = {
    html: "text/html", js: "text/javascript", css: "text/css",
    svg: "image/svg+xml", woff2: "font/woff2", ico: "image/x-icon",
  }[extension];
  const path = name === "index.html" ? "/" :
    name === "auth/redirect.html" ? "/auth/redirect" : "/" + name;
  files.set(path, { bytes, type });
}
// Same existing-suite pattern: ephemeral synthetic loopback TLS, no existing keys.
execFileSync("openssl", [
  "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
  "-subj", "/CN=managed-browser-test.invalid", "-addext", "subjectAltName=IP:127.0.0.1",
  "-keyout", join(temporary, "loopback.key"), "-out", join(temporary, "loopback.crt"),
], { stdio: "ignore" });
const csp = "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; connect-src 'self' https://login.microsoftonline.us; frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'";
const server = createServer({
  key: readFileSync(join(temporary, "loopback.key")),
  cert: readFileSync(join(temporary, "loopback.crt")),
}, (request, response) => {
  const path = new URL(request.url, "https://127.0.0.1:8772").pathname;
  const bridge = path === "/auth/redirect";
  response.setHeader("Content-Security-Policy", bridge ?
    csp.replace("frame-ancestors 'none'", "frame-ancestors 'self'") : csp);
  response.setHeader("X-Frame-Options", bridge ? "SAMEORIGIN" : "DENY");
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("Referrer-Policy", "no-referrer");
  response.setHeader("Cache-Control", "no-store");
  const file = files.get(path);
  if (!file || request.method !== "GET") { response.writeHead(404).end(); return; }
  response.setHeader("Content-Type", `${file.type}; charset=utf-8`);
  response.writeHead(200).end(file.bytes);
});
server.listen(8772, "127.0.0.1");
for (const signal of ["SIGINT", "SIGTERM"])
  process.once(signal, () => server.close(() => process.exit(0)));
