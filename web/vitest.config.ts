import { fileURLToPath } from "node:url";
import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  // The "@/..." paths the app uses, so tests can import components.
  // "server-only" is Next's build-time guard (an error in a client bundle);
  // tests run on the server side of that line, as Next's server build does.
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
      "server-only": fileURLToPath(new URL("node_modules/next/dist/compiled/server-only/empty.js", import.meta.url)),
    },
  },
  test: {
    // e2e/*.spec.ts are Playwright's, run by `npm run e2e` against a built site.
    exclude: [...configDefaults.exclude, "e2e/**"],
  },
});
