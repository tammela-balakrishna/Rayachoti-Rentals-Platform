import { createClient } from "./supabase/client";
import { uploadCloudinaryMedia } from "./cloudinary-upload";
import type {
  OwnerPlan,
  PropertyDetail,
  PropertyListResponse,
} from "./types";

const PUBLIC_API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const SERVER_API_URL =
  process.env.INTERNAL_API_URL || PUBLIC_API_URL;

export function getApiBaseUrl(): string {
  return typeof window === "undefined" ? SERVER_API_URL : PUBLIC_API_URL;
}

export async function fetchPropertiesSSR(params: {
  neighborhood?: string;
  bhk_type?: string;
  target_tenant?: string;
  max_rent?: string;
  verified_only?: string;
  q?: string;
  page?: string;
}): Promise<{ data: PropertyListResponse; apiOffline: boolean }> {
  const query = new URLSearchParams();
  if (params.neighborhood) query.set("neighborhood", params.neighborhood);
  if (params.bhk_type) query.set("bhk_type", params.bhk_type);
  if (params.target_tenant && params.target_tenant !== "Any") {
    query.set("target_tenant", params.target_tenant);
  }
  if (params.max_rent) query.set("max_rent", params.max_rent);
  if (params.verified_only === "true") query.set("verified_only", "true");
  if (params.q) query.set("q", params.q);
  if (params.page) query.set("page", params.page);

  const url = `${getApiBaseUrl()}/api/v1/properties?${query.toString()}`;
  try {
    const res = await fetch(url, { cache: "no-store" });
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

export async function fetchPropertyDetailSSR(
  slugOrId: string
): Promise<PropertyDetail | null> {
  try {
    const res = await fetch(
      `${getApiBaseUrl()}/api/v1/properties/${encodeURIComponent(slugOrId)}?track_view=false`,
      { cache: "no-store" }
    );
    if (!res.ok) return null;
    return (await res.json()) as PropertyDetail;
  } catch {
    return null;
  }
}

export async function fetchOwnerPlansSSR(): Promise<OwnerPlan[]> {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/v1/payments/plans`, {
      next: { revalidate: 300 },
    });
    if (!res.ok) return [];
    return (await res.json()) as OwnerPlan[];
  } catch {
    return [];
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("rr_access_token");
}

export async function clientApiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  let token = getStoredToken();
  if (typeof window !== "undefined" && process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY) {
    const { data } = await createClient().auth.getSession();
    if (data.session) token = data.session.access_token;
  }
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${PUBLIC_API_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detail =
          typeof errBody.detail === "string"
            ? errBody.detail
            : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }

  return (await res.json()) as T;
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
