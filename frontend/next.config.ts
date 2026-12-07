import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Allow the browser to call the local backend during dev.
  async rewrites() {
    return [];
  },
};

export default nextConfig;