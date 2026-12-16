// Serves ONLY the actual production dist-pilot bytes; no Vite transform,
// library alias, injected script, production mock flag or API fallback.
import { createServer } from "node:https";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const dist = fileURLToPath(new URL("../../dist-pilot/", import.meta.url));
const csp = "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; connect-src 'self' https://login.microsoftonline.us; frame-src 'self' https://login.microsoftonline.us; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'";
const files = new Map([
  ["/", { bytes: readFileSync(join(dist, "index.html")), type: "text/html" }],
  ["/auth/redirect", { bytes: readFileSync(join(dist, "auth/redirect.html")), type: "text/html" }],
]);
for (const name of readdirSync(join(dist, "assets"))) {
  if (!/^[\w.-]+\.(js|css)$/.test(name)) throw new Error("Unexpected production asset type");
  files.set(`/assets/${name}`, { bytes: readFileSync(join(dist, "assets", name)),
    type: name.endsWith(".js") ? "text/javascript" : "text/css" });
}
// Synthetic ephemeral loopback TLS only. Never reads existing certificates,
// custody files, cloud configuration, production keys or repository secrets.
const temporary = mkdtempSync(join(tmpdir(), "synthetic-pilot-browser-tls-"));
process.once("exit", () => rmSync(temporary, { recursive: true, force: true }));
execFileSync("openssl", [
  "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
  "-subj", "/CN=synthetic-pilot.invalid", "-addext", "subjectAltName=IP:127.0.0.1",
  "-keyout", join(temporary, "loopback.key"), "-out", join(temporary, "loopback.crt"),
], { stdio: "ignore" });
const server = createServer({
  key: readFileSync(join(temporary, "loopback.key")),
  cert: readFileSync(join(temporary, "loopback.crt")),
}, (request, response) => {
  const path = new URL(request.url, "https://127.0.0.1:18773").pathname;
  const bridge = path === "/auth/redirect";
  response.setHeader("Content-Security-Policy", bridge ? csp.replace("frame-ancestors 'none'", "frame-ancestors 'self'") : csp);
  response.setHeader("X-Frame-Options", bridge ? "SAMEORIGIN" : "DENY");
  response.setHeader("X-Content-Type-Options", "nosniff");
  response.setHeader("Referrer-Policy", "no-referrer");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  const file = files.get(path);
  if (!file || request.method !== "GET") { response.writeHead(404).end(); return; }
  response.setHeader("Content-Type", `${file.type}; charset=utf-8`);
  response.writeHead(200).end(file.bytes);
});
server.listen(18773, "127.0.0.1");
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => server.close(() => process.exit(0)));
}
