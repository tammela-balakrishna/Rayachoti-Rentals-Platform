/** Staged browser policy. Report-only until third-party integrations are validated in a browser.
 * Keep sources narrowly scoped; never add wildcard "*" or general script unsafe-eval.
 * Next.js 15 app-router injects inline bootstrap scripts; switching to an enforced nonce policy
 * requires runtime nonce propagation and dynamic rendering, so this policy is diagnostic.
 */
export const RENTAL_CSP_REPORT_ONLY = [
  "default-src 'self'",
  "base-uri 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self' https://accounts.google.com",
  "script-src 'self' 'unsafe-inline' https://www.gstatic.com https://checkout.razorpay.com https://accounts.google.com https://*.supabase.co",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "img-src 'self' data: blob: https://res.cloudinary.com https://*.cloudinary.com https://maps.geoapify.com https://*.amazonaws.com https://*.cloudfront.net https://*.googleusercontent.com",
  "font-src 'self' data: https://fonts.gstatic.com",
  "connect-src 'self' https://*.supabase.co wss://*.supabase.co https://*.amazonaws.com https://*.cloudinary.com https://api.cloudinary.com https://api.geoapify.com https://maps.geoapify.com https://fcm.googleapis.com https://firebaseinstallations.googleapis.com https://*.googleapis.com https://*.gstatic.com https://api.razorpay.com",
  "frame-src https://api.razorpay.com https://checkout.razorpay.com https://accounts.google.com",
  "media-src 'self' blob: https://res.cloudinary.com",
  "worker-src 'self' blob:",
  "manifest-src 'self'",
  "upgrade-insecure-requests",
].join("; ");
