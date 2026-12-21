"use client";

import { Home } from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { useState, type ComponentPropsWithoutRef } from "react";
import { rentalImageUrl, rentalImageSrcSet, type RentalImageWidth } from "@/lib/rental-images";

type Props = Omit<ComponentPropsWithoutRef<"img">, "src" | "srcSet" | "onError"> & {
  src: string;
  widthHint: RentalImageWidth;
  widths: readonly RentalImageWidth[];
};

/** Deliver appropriately sized public photos directly from the existing CDN. */
export function RentalImage({ src, widthHint, widths, sizes, alt="", ...props }: Props) {
  const [failedSource, setFailedSource] = useState<string | null>(null);
  const [failedOriginal,setFailedOriginal]=useState<string|null>(null);
  const {lang}=useAppContext();
  if(failedOriginal===src)return <span role="img" aria-label={alt||undefined} className={`flex items-center justify-center gap-2 bg-slate-100 text-slate-600 ${props.className||""}`}><Home aria-hidden="true" size={20}/><span className="text-xs">{lang==="te"?"ఫోటో అందుబాటులో లేదు":"Photo unavailable"}</span></span>;
  const optimized = failedSource !== src;
  const candidate = optimized ? rentalImageUrl(src, widthHint) : src;
  const srcSet = optimized ? rentalImageSrcSet(src, widths) : undefined;
  return <img {...props} alt={alt} src={candidate} srcSet={srcSet} sizes={srcSet ? sizes : undefined}
    decoding="async" onError={() => {
      // Strict Cloudinary transformation settings or old media must not hide photos.
      if (candidate !== src) setFailedSource(src);
      else setFailedOriginal(src);
    }} />;
}
