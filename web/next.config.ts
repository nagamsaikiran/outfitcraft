import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

export default function config(phase: string): NextConfig {
  const isDeveloping = phase === PHASE_DEVELOPMENT_SERVER;
  return {
    agentRules: false,
    devIndicators: false,
    experimental: { agentUpgrade: false, globalNotFound: true },
    // Builds plain files, which the Python service serves next to the API.
    output: isDeveloping ? undefined : "export",
    images: { unoptimized: true },
    turbopack: {
      rules: {
        "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
      },
    },
    ...(isDeveloping && {
      rewrites: async () => [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8000/api/:path*",
        },
      ],
    }),
  };
}
