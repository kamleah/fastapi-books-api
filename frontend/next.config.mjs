/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Makes `next build` produce a minimal self-contained server (.next/standalone) -
  // this is what Dockerfile.prod copies, which keeps the production image small.
  // Makes `next build` produce a minimal self-contained server (.next/standalone) -
  // this is what Dockerfile.prod copies, which keeps the production image small.
  output: "standalone",
};

export default nextConfig;
