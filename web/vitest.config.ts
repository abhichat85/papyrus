import { configDefaults, defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    // e2e/*.spec.ts are Playwright's, run by `npm run e2e` against a built site.
    exclude: [...configDefaults.exclude, "e2e/**"],
  },
});
