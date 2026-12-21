import { AMENITY_KEYS, BHK_OPTIONS, FURNISHING_OPTIONS, RAYACHOTI_NEIGHBORHOODS, TARGET_TENANT_OPTIONS } from "./rayachoti";
import type { BHKType, FurnishingType, TargetTenant } from "./types";

const PREFIX = "rr_listing_draft_v1:";
const MAX_AGE = 24 * 60 * 60 * 1000;
export type ListingDraft = {
  title: string; description: string; expectedDate: string; rentAmount: string;
  securityDeposit: string; bhkType: BHKType | ""; targetTenant: TargetTenant | "";
  furnishing: FurnishingType | ""; neighborhood: string; landmark: string;
  amenities: Record<string, boolean>; uploadedImages: string[]; listingStep: number;
};
const key = (id: string) => PREFIX + id;
const string = (v: unknown, limit: number) => typeof v === "string" ? v.slice(0, limit) : "";
const allowed = <T extends string>(items: readonly T[], v: unknown): T | "" => items.includes(v as T) ? v as T : "";
const photo = (v: unknown): v is string => {
  try { const url = new URL(String(v)); return typeof v === "string" && v.length <= 2048 && url.protocol === "https:" && url.hostname === "res.cloudinary.com" && !url.username && !url.password && !url.search && !url.hash; } catch { return false; }
};
export function sanitizeListingDraft(raw: unknown): ListingDraft | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const d = raw as Record<string, unknown>;
  const amenities: Record<string, boolean> = {};
  if (d.amenities && typeof d.amenities === "object") for (const item of AMENITY_KEYS) {
    const value = (d.amenities as Record<string, unknown>)[item.key];
    if (typeof value === "boolean") amenities[item.key] = value;
  }
  return {
    title: string(d.title, 180), description: string(d.description, 4000),
    expectedDate: /^\d{4}-\d{2}-\d{2}$/.test(String(d.expectedDate)) ? String(d.expectedDate) : "",
    rentAmount: /^\d{1,6}$/.test(String(d.rentAmount)) ? String(d.rentAmount) : "",
    securityDeposit: /^\d{1,7}$/.test(String(d.securityDeposit)) ? String(d.securityDeposit) : "",
    bhkType: allowed(BHK_OPTIONS,d.bhkType), targetTenant: allowed(TARGET_TENANT_OPTIONS,d.targetTenant),
    furnishing: allowed(FURNISHING_OPTIONS,d.furnishing),
    neighborhood: allowed(RAYACHOTI_NEIGHBORHOODS.map(n=>n.nameEn),d.neighborhood),
    landmark: string(d.landmark, 160), amenities,
    uploadedImages: Array.isArray(d.uploadedImages) ? [...new Set(d.uploadedImages.filter(photo))].slice(0,30) : [],
    // The exact address and coordinates are deliberately not persisted; re-enter at location step.
    listingStep: Math.min(1, Math.max(0, Number.isInteger(d.listingStep) ? Number(d.listingStep) : 0)),
  };
}
export function readListingDraft(id: string): ListingDraft | null {
  try {
    const raw = JSON.parse(sessionStorage.getItem(key(id)) || "null");
    if (!raw || raw.owner !== id || !Number.isFinite(raw.savedAt) || Date.now()-raw.savedAt > MAX_AGE || raw.savedAt > Date.now()) { sessionStorage.removeItem(key(id)); return null; }
    return sanitizeListingDraft(raw.data);
  } catch { return null; }
}
export function saveListingDraft(id: string, draft: ListingDraft) {
  try {
    const data = sanitizeListingDraft(draft);
    if (!data) return false;
    const hasData = Boolean(data.title || data.description || data.neighborhood || data.rentAmount || data.bhkType || data.uploadedImages.length || data.landmark || data.securityDeposit || data.targetTenant || data.furnishing || data.expectedDate || Object.keys(data.amenities).length);
    if (!hasData) {sessionStorage.removeItem(key(id)); return true;}
    sessionStorage.setItem(key(id), JSON.stringify({ owner:id, savedAt:Date.now(), data }));
    return true;
  } catch { return false; }
}
export function clearListingDraft(id: string) { try {sessionStorage.removeItem(key(id));} catch {} }
export function clearAllListingDrafts() {
  try { for (let i=sessionStorage.length-1; i>=0; i--) { const k=sessionStorage.key(i); if(k?.startsWith(PREFIX)) sessionStorage.removeItem(k); } } catch {}
}
