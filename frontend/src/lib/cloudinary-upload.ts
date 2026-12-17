type MediaKind = "image" | "video";
type SignedUpload = { upload_url: string; fields: Record<string, string | number>; public_id: string; resource_type: MediaKind };

export async function uploadCloudinaryMedia(file: File, kind: MediaKind, apiFetch: <T>(path: string, init: RequestInit) => Promise<T>, onProgress?: (percent: number) => void): Promise<string> {
  const max = (kind === "image" ? 5 : 50) * 1024 * 1024;
  if (file.size > max) throw new Error("File exceeds the media size limit.");
  const signed = await apiFetch<SignedUpload>("/media/sign-upload", {method: "POST", body: JSON.stringify({media_type: kind, content_type: file.type, file_size_bytes: file.size})});
  const form = new FormData();
  for (const [key, value] of Object.entries(signed.fields)) form.append(key, String(value));
  form.append("file", file);
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", signed.upload_url);
    xhr.timeout = 180000;
    xhr.upload.onprogress = event => { if (event.lengthComputable) onProgress?.(Math.round(event.loaded / event.total * 100)); };
    xhr.onload = () => xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new Error("Cloudinary upload failed."));
    xhr.onerror = xhr.ontimeout = () => reject(new Error("Media upload connection failed."));
    xhr.send(form);
  });
  const confirmed = await apiFetch<{secure_url: string}>("/media/confirm-upload", {method: "POST", body: JSON.stringify({public_id: signed.public_id, resource_type: kind})});
  return confirmed.secure_url;
}
