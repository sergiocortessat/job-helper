import { defineConfig } from "vitest/config";

export default defineConfig({
  // Makes the `@/` alias of tsconfig.json work in tests.
  resolve: { tsconfigPaths: true },
  test: {
    include: ["tests/unit/**/*.test.{ts,tsx}"],
  },
});
