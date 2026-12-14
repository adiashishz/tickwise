import type { NextConfig } from "next";

// The Django API runs separately (default http://127.0.0.1:8000). Proxying /api
// through Next keeps the browser on one origin, so no CORS setup is needed.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    // Chat answers can take several model calls; the default 30 s proxy timeout is too tight.
    proxyTimeout: 120_000,
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};

export default nextConfig;
