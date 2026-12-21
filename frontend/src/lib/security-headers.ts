/** Diagnostic only: enforce only after real-provider browser validation. */
function configuredOrigin(value: string | undefined): string | undefined {
  if (!value || /[\s;*]/.test(value)) return undefined;
  try {
    const url = new URL(value);
    if (url.username || url.password) return undefined;
    if (url.protocol === "https:" ||
        (url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))) {
      return url.origin;
    }
  } catch { /* Invalid configuration is never inserted into a header. */ }
  return undefined;
}

export function buildRentalCspReportOnly(apiUrl?: string, supabaseUrl?: string): string {
  const api = configuredOrigin(apiUrl || "http://localhost:8000");
  const auth = configuredOrigin(supabaseUrl);
  const realtime = auth?.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
  const connect = [
    "'self'", api, auth, realtime,
    "https://api.cloudinary.com", "https://*.cloudinary.com",
    "https://api.geoapify.com", "https://maps.geoapify.com",
    "https://fcm.googleapis.com", "https://firebaseinstallations.googleapis.com",
    "https://*.googleapis.com", "https://*.gstatic.com", "https://api.razorpay.com",
  ].filter(Boolean);
  return [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "form-action 'self' https://accounts.google.com",
    "script-src 'self' 'unsafe-inline' https://www.gstatic.com https://checkout.razorpay.com https://accounts.google.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "img-src 'self' data: blob: https://res.cloudinary.com https://*.cloudinary.com https://maps.geoapify.com https://*.amazonaws.com https://*.cloudfront.net https://*.googleusercontent.com",
    "font-src 'self' data: https://fonts.gstatic.com",
    "connect-src " + [...new Set(connect)].join(" "),
    "frame-src https://api.razorpay.com https://checkout.razorpay.com https://accounts.google.com",
    "media-src 'self' blob: https://res.cloudinary.com",
    "worker-src 'self' blob:",
    "manifest-src 'self'",
  ].join("; ");
}

export const RENTAL_CSP_REPORT_ONLY = buildRentalCspReportOnly(
  process.env.NEXT_PUBLIC_API_URL, process.env.NEXT_PUBLIC_SUPABASE_URL,
);


// Compatible baseline is enforced even while the full fetch policy is being staged.
// Enforce all directives only after the operator has verified real provider flows.
export const RENTAL_CSP_BASELINE = "base-uri 'self'; object-src 'none'; frame-ancestors 'none'";
export function enforcedRentalCsp(mode: string | undefined, candidate = RENTAL_CSP_REPORT_ONLY): string {
  return mode === "full" ? candidate : RENTAL_CSP_BASELINE;
}
