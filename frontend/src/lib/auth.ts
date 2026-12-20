import type { UserPublic } from "./types";
import { createClient, authConfigured } from "./supabase/client";
export { authConfigured };
export const PASSWORD_MIN = 8;
export const roleHome = (role: UserPublic["role"]) =>
  ({
    tenant: "/",
    landlord: "/dashboard",
    field_agent: "/admin/verifications",
    admin: "/admin",
  })[role];
export const validPhone = (value: string) =>
  /^(?:\+91|91|0)?[6-9]\d{9}$/.test(value.replace(/[\s-]/g, ""));
export function errorMessage(error: unknown) {
  const e = error as { status?: number; code?: string; message?: string };
  if (e?.status === 429 || e?.code === "over_email_send_rate_limit")
    return "Too many requests. Please wait and try again.";
  return e instanceof Error
    ? e.message
    : "Unable to complete your request. Please try again.";
}
export function clearLegacy() {
  if (typeof window !== "undefined")
    for (const key of ["rr_access_token", "rr_refresh_token", "rr_user"])
      localStorage.removeItem(key);
}
export async function currentToken() {
  if (!authConfigured || typeof window === "undefined") return null;
  const { data, error } = await createClient().auth.getSession();
  if (error) return null;
  return data.session?.access_token ?? null;
}
export function saveVerification(
  email: string,
  kind: "signup" | "migration",
) {
  sessionStorage.setItem(
    "rr_email_verification",
    JSON.stringify({ email, kind, sentAt: Date.now() }),
  );
}
export type Verification = {
  email: string;
  kind: "signup" | "migration";
  sentAt: number;
};
export function readVerification(): Verification | null {
  try {
    const v = JSON.parse(
      sessionStorage.getItem("rr_email_verification") || "null",
    );
    return v &&
      typeof v.email === "string" &&
      ["signup", "migration"].includes(v.kind) &&
      typeof v.sentAt === "number"
      ? v
      : null;
  } catch {
    return null;
  }
}

/** UI-only routing hint. The API independently validates the signed claims. */
export function isEmailCodeSession(token: string): boolean {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(payload)).amr?.some(
      (entry: { method: string }) => entry.method === "otp",
    ) === true;
  } catch {
    return false;
  }
}

const PROPERTY_RETURN = /^\/properties\/[a-zA-Z0-9-]+(?:#(?:owner-contact|visit-scheduling))?$/;
const PROPERTY_TOOLS_RETURN = /^\/property-tools\/[a-zA-Z0-9-]+$/;
const LOCAL_RETURN_PATHS = new Set(["/my-rentals","/requirements","/saved","/visits","/notifications","/discover","/assistant","/digest","/visit-plan","/reports","/market-intelligence"]);
export function rememberPropertyReturn(value: string | null) {
  if (value && (PROPERTY_RETURN.test(value) || PROPERTY_TOOLS_RETURN.test(value) || LOCAL_RETURN_PATHS.has(value))) sessionStorage.setItem("rr_property_return", value);
  else if (value !== null) sessionStorage.removeItem("rr_property_return");
}
export function postLoginDestination(role: UserPublic["role"]) {
  const target = sessionStorage.getItem("rr_property_return");
  sessionStorage.removeItem("rr_property_return");
  if ((target === "/notifications" || target === "/discover" || target === "/assistant") && (role === "tenant" || role === "landlord")) return target;
  if (target === "/visits" && (role === "tenant" || role === "landlord")) return target;
  if ((target === "/saved" || target === "/digest" || target === "/visit-plan") && role === "tenant") return target;
  if (target === "/my-rentals" && role === "tenant") return target;
  if (target === "/reports") return target;
  if (target && (target === "/market-intelligence" || PROPERTY_TOOLS_RETURN.test(target)) && (role === "landlord" || role === "admin")) return target;
  if (target === "/requirements" && (role === "tenant" || role === "landlord")) return target;
  return role === "tenant" && target && PROPERTY_RETURN.test(target) ? target : roleHome(role);
}
