/** @type {import('next').NextConfig} */
const API_ORIGIN = process.env.ACTPATH_API_ORIGIN || "https://actpath-api.vercel.app";

const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    // One public domain: the browser calls /api/* on the web app and Vercel proxies to the Python API.
    return [{ source: "/api/:path*", destination: `${API_ORIGIN}/api/:path*` }];
  },
};

export default nextConfig;
