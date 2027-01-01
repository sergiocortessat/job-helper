import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const nextConfig: NextConfig = {
  // Stops `next dev` from writing AGENTS.md and CLAUDE.md: the repository has its own.
  agentRules: false,
  experimental: {
    agentUpgrade: false,
    // Experimental in Next.js. Keeps a visited page in the browser for 30 days, so going back to
    // it asks the web server for nothing and the copy of its item is drawn at once. It is safe
    // because the pages hold no data of the person: the browser reads that from the API.
    staleTimes: { dynamic: 30 * 24 * 60 * 60, static: 30 * 24 * 60 * 60 },
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

const withNextIntl = createNextIntlPlugin("./lib/i18n/request.ts");

export default withNextIntl(nextConfig);
