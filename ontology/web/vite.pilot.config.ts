import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

// Separate build-time entry. There is deliberately no runtime mode selector.
export default defineConfig({
  root: fileURLToPath(new URL("./pilot", import.meta.url)),
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    fs: {
      allow: [
        fileURLToPath(new URL(".", import.meta.url)),
        fileURLToPath(new URL("../contracts/catalog.schema.json", import.meta.url)),
      ],
    },
  },
  build: {
    outDir: fileURLToPath(new URL("./dist-pilot", import.meta.url)),
    emptyOutDir: true,
    rollupOptions: {
      input: {
        index: fileURLToPath(new URL("./pilot/index.html", import.meta.url)),
        redirect: fileURLToPath(new URL("./pilot/auth/redirect.html", import.meta.url)),
      },
    },
  },
});
