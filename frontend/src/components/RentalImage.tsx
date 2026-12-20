"use client";

import { useState, type ComponentPropsWithoutRef } from "react";
import { rentalImageUrl, rentalImageSrcSet, type RentalImageWidth } from "@/lib/rental-images";

type Props = Omit<ComponentPropsWithoutRef<"img">, "src" | "srcSet" | "onError"> & {
  src: string;
  widthHint: RentalImageWidth;
  widths: readonly RentalImageWidth[];
};

/** Deliver appropriately sized public photos directly from the existing CDN. */
export function RentalImage({ src, widthHint, widths, sizes, ...props }: Props) {
  const [failedSource, setFailedSource] = useState<string | null>(null);
  const optimized = failedSource !== src;
  const candidate = optimized ? rentalImageUrl(src, widthHint) : src;
  const srcSet = optimized ? rentalImageSrcSet(src, widths) : undefined;
  return <img {...props} src={candidate} srcSet={srcSet} sizes={srcSet ? sizes : undefined}
    decoding="async" onError={() => {
      // Strict Cloudinary transformation settings or old media must not hide photos.
      if (candidate !== src) setFailedSource(src);
    }} />;
}
