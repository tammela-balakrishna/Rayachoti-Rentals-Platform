import { cache } from "react";
import { currentToken } from "./auth";
import { uploadCloudinaryMedia } from "./cloudinary-upload";
import type {
  OwnerPlan,
  PublicPropertyDetail,
  PropertyListResponse,
} from "./types";

const PUBLIC_API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const SERVER_API_URL =
  process.env.INTERNAL_API_URL || PUBLIC_API_URL;

export function getApiBaseUrl(): string {
  return typeof window === "undefined" ? SERVER_API_URL : PUBLIC_API_URL;
}

// Keep public reads fresh: availability and suspension changes must not linger in a shared cache.
const PUBLIC_READ_TIMEOUT_MS = 12_000;

const SEARCH_KEYS = ["neighborhood", "bhk_type", "target_tenant", "furnishing", "min_rent", "max_rent", "max_move_in", "amenity", "verified_only", "q", "sort_by", "upcoming_days", "page"] as const;
export type SearchValues = Record<string, string | string[] | undefined>;

export function searchFilterKey(values: SearchValues) {
  return JSON.stringify(SEARCH_KEYS.filter(key => key !== "page").map(key => [key, values[key]]));
}

export async function fetchPropertiesSSR(params: SearchValues): Promise<{ data: PropertyListResponse; apiOffline: boolean; invalidFilters?: boolean }> {
  const query = new URLSearchParams();
  for (const key of SEARCH_KEYS) {
    const value = params[key];
    for (const entry of Array.isArray(value) ? value : value ? [value] : []) {
      if (entry && !(key === "target_tenant" && entry === "Any")) query.append(key, entry);
    }
  }

  const url = `${getApiBaseUrl()}/api/v1/properties?${query.toString()}`;
  try {
    const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(PUBLIC_READ_TIMEOUT_MS) });
    if (res.status === 422) {
      return { apiOffline: false, invalidFilters: true, data: {items: [], total: 0, page: 1, page_size: 12, total_pages: 0} };
    }
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const data = (await res.json()) as PropertyListResponse;
    return { data, apiOffline: false };
  } catch {
    return {
      apiOffline: true,
      data: {
        items: [],
        total: 0,
        page: 1,
        page_size: 12,
        total_pages: 0,
      },
    };
  }
}

type PropertyDetailResult =
  | { status: "ok"; property: PublicPropertyDetail }
  | { status: "not-found" }
  | { status: "unavailable" };

// React cache deduplicates metadata and page reads within the same render.
// This is not a cross-request cache; it cannot retain expired/suspended listings.
export const fetchPropertyDetailSSR = cache(async (
  slugOrId: string
): Promise<PropertyDetailResult> => {
  try {
    const res = await fetch(
      `${getApiBaseUrl()}/api/v1/properties/${encodeURIComponent(slugOrId)}?track_view=false`,
      { cache: "no-store", signal: AbortSignal.timeout(PUBLIC_READ_TIMEOUT_MS) }
    );
    if (res.status === 404) return { status: "not-found" };
    if (!res.ok) return { status: "unavailable" };
    return { status: "ok", property: (await res.json()) as PublicPropertyDetail };
  } catch {
    return { status: "unavailable" };
  }
});

export async function fetchOwnerPlansSSR(): Promise<OwnerPlan[]> {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/payments/plans`, {
      next: { revalidate: 300 },
      signal: AbortSignal.timeout(PUBLIC_READ_TIMEOUT_MS),
    });
    if (!res.ok) return [];
    return (await res.json()) as OwnerPlan[];
  } catch {
    return [];
  }
}

export async function clientApiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const controller = new AbortController();
  const callerSignal = options.signal;
  const cancel = () => controller.abort(callerSignal?.reason);
  if (callerSignal?.aborted) cancel();
  else callerSignal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => controller.abort(), 20_000);
  try {
    const headers = new Headers(options.headers);
    if (options.body != null && !headers.has("Content-Type") && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (!headers.has("Authorization")) {
      // Bound session lookup as well as the network request.
      const token = await new Promise<Awaited<ReturnType<typeof currentToken>>>((resolve, reject) => {
        const abort = () => reject(new Error("Request cancelled or timed out."));
        if (controller.signal.aborted) { abort(); return; }
        controller.signal.addEventListener("abort", abort, { once: true });
        currentToken().then(resolve, reject).finally(() => controller.signal.removeEventListener("abort", abort));
      });
      if (token) headers.set("Authorization", `Bearer ${token}`);
    }
    const res = await fetch(`${PUBLIC_API_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
      cache: "no-store",
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (typeof errBody?.detail === "string") detail = errBody.detail;
      } catch {
        // Ignore non-JSON error responses.
      }
      throw new Error(detail);
    }
    return (await res.json()) as T;
  } catch (error) {
    if (controller.signal.aborted && !callerSignal?.aborted) {
      throw new Error("Request timed out. Please check your connection and try again.");
    }
    throw error;
  } finally {
    clearTimeout(timer);
    callerSignal?.removeEventListener("abort", cancel);
  }
}

export async function uploadMediaFile(
  file: File,
  mediaType: "image" | "video",
  onProgress?: (percent: number) => void
): Promise<string> {
  return uploadCloudinaryMedia(file, mediaType,
    <T>(path: string, init: RequestInit) => clientApiFetch<T>(`/api/v1${path}`, init),
    onProgress);
}
