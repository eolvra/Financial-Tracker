import type { NextConfig } from "next";

// The browser only talks to Next.js; /api/* is proxied to the FastAPI backend. This keeps
// one origin (no CORS) and lets the backend stay private when deployed.
const backend = process.env.BACKEND_URL || "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
