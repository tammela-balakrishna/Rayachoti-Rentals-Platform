// Browser PKCE flow for the existing client-side authentication architecture.
const base = process.env.NEXT_PUBLIC_SUPABASE_URL?.replace(/\/$/, "");
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
export const googleConfigured = Boolean(base && key);
export async function startGoogleLogin() {
  if (!base || !key) throw new Error("Google login is not configured.");
  const verifier = Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2, "0")).join("");
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  const challenge = btoa(String.fromCharCode(...new Uint8Array(digest))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  sessionStorage.setItem("rr_pkce_verifier", verifier);
  const params = new URLSearchParams({provider:"google", redirect_to:location.origin+"/auth/callback", code_challenge:challenge, code_challenge_method:"s256"});
  location.assign(base + "/auth/v1/authorize?" + params);
}
export async function exchangeGoogleCode(code: string): Promise<{access_token:string;refresh_token:string}> {
  const verifier = sessionStorage.getItem("rr_pkce_verifier");
  sessionStorage.removeItem("rr_pkce_verifier");
  if (!base || !key || !verifier) throw new Error("Login attempt expired. Please start again.");
  const res = await fetch(base+"/auth/v1/token?grant_type=pkce", {method:"POST",headers:{apikey:key,"Content-Type":"application/json"},body:JSON.stringify({auth_code:code,code_verifier:verifier})});
  if (!res.ok) throw new Error("Google sign-in failed. Please try again.");
  const data = await res.json();
  if (!data.access_token || !data.refresh_token) throw new Error("Invalid session response.");
  return data;
}
