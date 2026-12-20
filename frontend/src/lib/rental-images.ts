// Keep transformations to three reusable widths. Unknown, signed, or already
// transformed URLs are never rewritten; legacy media continues to work.
const WIDTHS = [480, 960, 1440] as const;
export type RentalImageWidth = typeof WIDTHS[number];

export function rentalImageUrl(source: string, width: RentalImageWidth): string {
  try {
    const url = new URL(source);
    if (url.origin !== "https://res.cloudinary.com" ||
        url.username || url.password || url.search || url.hash) return source;
    const match = url.pathname.match(/^\/(\w[\w-]*)\/image\/upload\/(v\d+\/[\w./-]+\.(?:jpe?g|png|webp|avif))$/i);
    if (!match) return source;
    return `${url.origin}/${match[1]}/image/upload/c_limit,w_${width},f_auto,q_auto/${match[2]}`;
  } catch {
    return source;
  }
}

export function rentalImageSrcSet(source: string, widths: readonly RentalImageWidth[] = WIDTHS): string | undefined {
  if (rentalImageUrl(source, widths[0]) === source) return undefined;
  return widths.map(width => `${rentalImageUrl(source, width)} ${width}w`).join(", ");
}
