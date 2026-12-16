// Test-only composition for behavioral fault injection. Compile the real pilot
// source with ONLY MSAL substituted; no dev/HMR client or production mock flag.
// Actual dist-pilot + real bundled MSAL/CSP are independently tested by
// built.playwright.config.ts, not by this synthetic-auth fixture.
import { build } from "vite";
import { createServer } from "node:http";
import { mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const temporary = mkdtempSync(join(tmpdir(), "synthetic-pilot-browser-build-"));
process.once("exit", () => rmSync(temporary, { recursive: true, force: true }));
await build({
  configFile: fileURLToPath(new URL("../../vite.pilot.config.ts", import.meta.url)),
  logLevel: "error",
  resolve: {
    alias: [{
      find: /^@azure\/msal-browser$/,
      replacement: fileURLToPath(new URL("./msal.fixture.ts", import.meta.url)),
    }],
  },
  build: { outDir: temporary, emptyOutDir: true },
});
const files = new Map([
  ["/", { bytes: readFileSync(join(temporary, "index.html")), type: "text/html" }],
]);
for (const name of readdirSync(join(temporary, "assets"))) {
  if (!/^[\w.-]+\.(js|css)$/.test(name)) throw new Error("Unexpected test asset type");
  files.set(`/assets/${name}`, { bytes: readFileSync(join(temporary, "assets", name)),
    type: name.endsWith(".js") ? "text/javascript" : "text/css" });
}
const server = createServer((request, response) => {
  const path = new URL(request.url, "http://127.0.0.1:18773").pathname;
  const file = files.get(path);
  if (!file || request.method !== "GET") { response.writeHead(404).end(); return; }
  response.setHeader("Content-Type", `${file.type}; charset=utf-8`);
  response.setHeader("Cache-Control", "no-store");
  response.writeHead(200).end(file.bytes);
});
server.listen(18773, "127.0.0.1");
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => server.close(() => process.exit(0)));
}
