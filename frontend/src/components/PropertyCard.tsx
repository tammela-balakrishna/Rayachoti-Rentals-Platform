"use client";

import Link from "next/link";
import { ArrowUpRight, BadgeCheck, Home, MapPin, Sparkles, Video } from "lucide-react";
import { formatINR, rentalTypeLabel } from "@/lib/rayachoti";
import type { PropertySummary } from "@/lib/types";
import { RentalImage } from "./RentalImage";
import { AvailabilityLabel } from "./AvailabilityLabel";
import { PropertyActions } from "./PropertyActions";
import { useAppContext } from "./LanguageProvider";

export function PropertyCard({ property }: { property: PropertySummary }) {
  const {t,lang}=useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  const image=property.images[0];
  const href=`/properties/${property.slug}`;
  return <article className="rr-surface group flex flex-col overflow-hidden motion-safe:transition hover:border-brand-500/50">
    <Link href={href} className="relative block aspect-[16/10] w-full overflow-hidden bg-slate-100" aria-label={property.title}>
      {image?<RentalImage src={image} widthHint={480} widths={[480,960]} sizes="(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw" loading="lazy" alt={property.title} className="h-full w-full object-cover"/>:
        <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-brand-50 text-brand-700"><Home size={36} aria-hidden="true"/><span className="px-2 text-center text-sm font-medium">{tr("No photo available","ఫోటో అందుబాటులో లేదు")}</span></div>}
      <div className="absolute inset-x-3 top-3 flex flex-wrap gap-1.5">
        {property.is_verified?<span className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-bold text-brand-900 shadow-sm"><BadgeCheck size={15} aria-hidden="true"/>{t("verifiedBadge")}</span>:property.plan_tier!=="Free"&&(!property.plan_expires_at||Date.parse(property.plan_expires_at)>Date.now())?<span className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-bold text-slate-800 shadow-sm"><Sparkles size={14} aria-hidden="true"/>{t("featuredBadge")}</span>:null}
      </div>
      {property.video_url&&<span className="absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-lg bg-slate-900/90 px-2 py-1 text-xs text-white"><Video size={14} aria-hidden="true"/>{tr("Video","వీడియో")}</span>}
    </Link>
    <div className="flex min-w-0 flex-1 flex-col p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-xl font-bold tracking-tight text-slate-900">{formatINR(property.rent_amount)} <span className="text-sm font-normal text-slate-600">{t("perMonth")}</span></p>
        <span className="rounded-lg bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-700">{rentalTypeLabel(property.bhk_type,lang)}</span>
      </div>
      <h3 className="mt-2 min-w-0 [overflow-wrap:anywhere] text-lg font-semibold leading-snug text-slate-900"><Link href={href} className="hover:text-brand-700">{property.title}</Link></h3>
      <p className="mt-1.5 flex items-start gap-1.5 text-sm text-slate-600"><MapPin size={16} className="mt-0.5 shrink-0 text-brand-600" aria-hidden="true"/><span className="break-words [overflow-wrap:anywhere]">{property.neighborhood}{property.landmark?` · ${property.landmark}`:""}</span></p>
      <p className="mt-3 text-sm text-slate-600">{t("deposit")}: <strong className="text-slate-900">{property.security_deposit === null ? tr("Contact owner","యజమానిని సంప్రదించండి") : formatINR(property.security_deposit)}</strong></p>
      <p className="mt-1 text-sm text-slate-600">{tr("First month + deposit","మొదటి నెల అద్దె + డిపాజిట్")}: <strong className="text-slate-900">{property.security_deposit === null ? tr("Not specified","తెలియదు") : formatINR(property.rent_amount+property.security_deposit)}</strong></p>
      <div className="mt-3"><AvailabilityLabel property={property}/></div>
      <div className="mt-auto pt-4">
        <PropertyActions id={property.id} slug={property.slug}/>
        <Link href={href} className="rr-button rr-primary mt-3 w-full">{t("viewDetails")}<ArrowUpRight size={16} aria-hidden="true"/></Link>
      </div>
    </div>
  </article>;
}

