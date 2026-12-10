import { build } from "esbuild";
import { copyFile, mkdir } from "node:fs/promises";

await mkdir("dist/assets", { recursive: true });
await mkdir("dist/auth/redirect", { recursive: true });
await mkdir("dist/assets/brand", { recursive: true });
const brandRoot = new URL("../../../images/", import.meta.url);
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
  copyFile(new URL("quartermaster-icon.png", brandRoot), "dist/assets/brand/quartermaster-icon.png"),
  ...["ico", "16.png", "32.png", "48.png", "180.png", "192.png", "512.png"].map((size) => {
    const name = size === "ico" ? "quartermaster-favicon.ico" : `quartermaster-favicon-${size}`;
    return copyFile(new URL(`quartermaster-favicon/${name}`, brandRoot), `dist/assets/brand/${name}`);
  }),
]);
