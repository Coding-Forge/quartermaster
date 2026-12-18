import { defineConfig } from "vite";
import type { Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

// Operator-selected build only: no browser-selected runtime/backend mode.
// The fingerprint must be supplied from the reviewed backend's
// api.managed_app.wire_fingerprint(), never invented or inferred by this build.
export default defineConfig(({ command }) => {
  if (command !== "build") throw new Error("Managed assets require an explicit operator-selected build.");
  const buildId = process.env.ONTOLOGY_MANAGED_BUILD_ID;
  const fingerprint = process.env.ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT;
  if (!buildId || !/^[a-zA-Z0-9._-]{1,128}$/.test(buildId) ||
      !fingerprint || !/^[0-9a-f]{64}$/.test(fingerprint)) {
    throw new Error("Managed build requires ONTOLOGY_MANAGED_BUILD_ID and the approved ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT.");
  }
  const manifest: Plugin = {
    name: "ontology-managed-pinned-assets",
    apply: "build",
    enforce: "post",
    transformIndexHtml: {
      order: "post",
      handler: () => [
        { tag: "meta", attrs: { name: "ontology-managed-build", content: buildId } },
        { tag: "meta", attrs: { name: "ontology-managed-contract-fingerprint", content: fingerprint } },
      ],
    },
    generateBundle: {
      order: "post",
      handler(_options, bundle) {
        const assets: Record<string, string> = {};
        for (const name of Object.keys(bundle).sort()) {
          if (!/^(?:assets\/[a-zA-Z0-9._/-]+|index\.html|auth\/redirect\.html)$/.test(name) ||
              !/\.(?:html|js|css|svg|woff2|ico)$/.test(name) || name.includes("..") || name.includes("\\")) {
            throw new Error("Unexpected managed build asset.");
          }
          const item = bundle[name];
          const bytes = item.type === "chunk" ? item.code : item.source;
          if (Buffer.byteLength(bytes) > 8_388_608) throw new Error("Managed asset exceeds the factory bound.");
          assets[name] = createHash("sha256").update(bytes).digest("hex");
        }
        if (!assets["index.html"] || !assets["auth/redirect.html"] || Object.keys(assets).length > 256) {
          throw new Error("Managed entry assets are missing or exceed factory bounds.");
        }
        const source = JSON.stringify({ build_id: buildId, mode: "source-backed-managed",
          contract: "ontology-managed-records-v1", contract_fingerprint: fingerprint, assets });
        if (Buffer.byteLength(source) > 65_536) throw new Error("Managed asset manifest exceeds the factory bound.");
        this.emitFile({ type: "asset", fileName: "managed-build.json", source });
      },
    },
  };
  return {
  root: fileURLToPath(new URL("./managed", import.meta.url)),
  plugins: [react(), manifest],
  resolve: {
    alias: { "/src": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    outDir: fileURLToPath(new URL("./dist-managed", import.meta.url)),
    emptyOutDir: true,
    rollupOptions: {
      input: {
        index: fileURLToPath(new URL("./managed/index.html", import.meta.url)),
        redirect: fileURLToPath(new URL("./managed/auth/redirect.html", import.meta.url)),
      },
    },
  },
  };
});
