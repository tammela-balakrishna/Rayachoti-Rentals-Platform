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
  const token = getStoredToken();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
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
  mediaType: "image" | "video"
): Promise<string> {
  const token = getStoredToken();
  const contentType =
    file.type || (mediaType === "image" ? "image/jpeg" : "video/mp4");

  const presignRes = await fetch(`${PUBLIC_API_URL}/api/v1/media/presigned-url`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      media_type: mediaType,
      content_type: contentType,
      file_size_bytes: file.size,
    }),
  });

  if (presignRes.ok) {
    const presigned = (await presignRes.json()) as {
      upload_url: string;
      public_url: string;
      required_headers: Record<string, string>;
    };
    const putRes = await fetch(presigned.upload_url, {
      method: "PUT",
      headers: presigned.required_headers,
      body: file,
    });
    if (!putRes.ok) {
      throw new Error(`S3 upload failed (${putRes.status})`);
    }
    return presigned.public_url;
  }

  // Fallback to local development upload endpoint when S3 credentials aren't configured
  if (presignRes.status === 503) {
    const formData = new FormData();
    formData.append("media_type", mediaType);
    formData.append("file", file);
    const localData = await clientApiFetch<{ public_url: string }>(
      "/api/v1/media/upload-local",
      {
        method: "POST",
        body: formData,
      }
    );
    return localData.public_url;
  }

  let detail = `Media upload failed (${presignRes.status})`;
  try {
    const err = await presignRes.json();
    if (err?.detail) detail = String(err.detail);
  } catch {
    // ignore parse error
  }
  throw new Error(detail);
}
