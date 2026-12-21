import type { NextConfig } from "next";
import { RENTAL_CSP_REPORT_ONLY, enforcedRentalCsp } from "./src/lib/security-headers";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(self), geolocation=(self), microphone=(self)" },
        { key: "Content-Security-Policy", value: enforcedRentalCsp(process.env.RENTAL_CSP_MODE) },
        { key: "Content-Security-Policy-Report-Only", value: RENTAL_CSP_REPORT_ONLY },
      ],
    }];
  },
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "res.cloudinary.com" },
      { protocol: "https", hostname: "**.amazonaws.com" },
      { protocol: "https", hostname: "**.cloudfront.net" },
      { protocol: "http", hostname: "localhost", port: "8000" },
    ],
  },
};
export default nextConfig;
