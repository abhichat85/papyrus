import { fileURLToPath } from "node:url";
import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  // The "@/..." paths the app uses, so tests can import components.
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)) } },
  test: {
    // e2e/*.spec.ts are Playwright's, run by `npm run e2e` against a built site.
    exclude: [...configDefaults.exclude, "e2e/**"],
  },
});
