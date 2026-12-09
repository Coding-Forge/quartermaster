import { build } from "esbuild";
import { copyFile, mkdir } from "node:fs/promises";

await mkdir("dist/assets", { recursive: true });
await mkdir("dist/auth/redirect", { recursive: true });
await build({
  entryPoints: ["src/app.js", "src/auth.js", "src/bridge.js"],
  outdir: "dist/assets",
  bundle: true,
  format: "esm",
  target: "es2022",
  minify: true,
  legalComments: "eof",
  external: ["./auth.js"],
});
await Promise.all([
  copyFile("src/index.html", "dist/index.html"),
  copyFile("src/redirect.html", "dist/auth/redirect/index.html"),
  copyFile("src/styles.css", "dist/assets/styles.css"),
]);
