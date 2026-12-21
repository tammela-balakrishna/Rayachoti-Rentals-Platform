"use client";

import Link from "next/link";
import {
  ArrowUpRight,
  BadgeCheck,
  Car,
  Droplets,
  Eye,
  Home,
  MapPin,
  Sparkles,
  Users,
  Video,
  Zap,
} from "lucide-react";
import { formatINR, rentalTypeLabel } from "@/lib/rayachoti";
import type { PropertySummary } from "@/lib/types";
import { RentalImage } from "./RentalImage";
import { AvailabilityLabel } from "@/components/AvailabilityLabel";
import { PropertyActions } from "./PropertyActions";
import { useAppContext } from "./LanguageProvider";

export function PropertyCard({ property }: { property: PropertySummary }) {
  const { t, lang } = useAppContext();
  const coverImage = property.images[0];

  return (
    <article className="group flex min-w-0 flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-card transition duration-300 motion-safe:hover:-translate-y-1 hover:shadow-card-hover">
      <Link href={`/properties/${property.slug}`} className="relative block aspect-[4/3] w-full overflow-hidden bg-slate-100">
        {coverImage ? (
          <RentalImage
            src={coverImage}
            widthHint={480}
            widths={[480, 960]}
            sizes="(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw"
            loading="lazy"
            alt={property.title}
            className="h-full w-full object-cover transition duration-500 motion-safe:group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-gradient-to-br from-brand-50 via-white to-saffron-50 text-slate-400">
            <Home className="h-10 w-10 text-brand-600/50" />
            <span className="text-xs font-semibold text-slate-600">
              {rentalTypeLabel(property.bhk_type,lang)} • {property.neighborhood}
            </span>
          </div>
        )}

        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-slate-950/80 via-slate-950/30 to-transparent" />

        {/* Top badges */}
        <div className="absolute left-3 right-3 top-3 flex flex-wrap gap-1.5">
          {property.is_verified && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600/95 px-2.5 py-1 text-[11px] font-bold text-white shadow-sm backdrop-blur">
              <BadgeCheck className="h-3.5 w-3.5" />
              {t("verifiedBadge")}
            </span>
          )}
          {!property.is_verified && property.plan_tier !== "Free" && (
            <span className="inline-flex items-center gap-1 rounded-full bg-brand-600/95 px-2.5 py-1 text-[11px] font-bold text-white shadow-sm backdrop-blur">
              <Sparkles className="h-3.5 w-3.5" />
              {t("featuredBadge")}
            </span>
          )}
        </div>

        {/* Bottom price overlay */}
        <div className="absolute bottom-3 left-3 right-3 flex flex-wrap items-end justify-between gap-2 text-white">
          <div>
            <p className="text-lg sm:text-xl font-extrabold leading-none tracking-tight">
              {formatINR(property.rent_amount)}
              <span className="ml-1 text-xs font-medium text-slate-200">
                {t("perMonth")}
              </span>
            </p>
            <p className="mt-1 text-[11px] font-medium text-slate-200">
              {t("deposit")}: {formatINR(property.security_deposit)}
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            {property.video_url && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-950/70 px-2 py-0.5 text-[10px] font-semibold backdrop-blur">
                <Video className="h-3 w-3" /> Video
              </span>
            )}
            <span className="rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-bold text-slate-900 shadow-sm">
              {rentalTypeLabel(property.bhk_type,lang)}
            </span>
          </div>
        </div>
      </Link>

      <div className="flex min-w-0 flex-1 flex-col p-4 sm:p-5">
        <h3 className="line-clamp-2 break-words text-lg font-bold leading-snug text-slate-900 transition group-hover:text-brand-700">
          <Link href={`/properties/${property.slug}`}>{property.title}</Link>
        </h3>

        <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-slate-600">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-saffron-600" />
          <span className="truncate">
            {property.neighborhood}
            {property.landmark ? ` • ${property.landmark}` : ""}
          </span>
        </p>

        <p className="mt-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
          {lang === "te" ? "అద్దె + డిపాజిట్" : "First month + deposit"}: <strong>{formatINR(property.rent_amount + property.security_deposit)}</strong>
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-1.5 text-[11px] font-medium text-slate-600">
          <span className="inline-flex items-center gap-1 rounded-lg bg-stone-100 px-2 py-1">
            <Users className="h-3 w-3 text-slate-500" />
            {property.target_tenant}
          </span>
          <span className="rounded-lg bg-stone-100 px-2 py-1">
            {property.furnishing}
          </span>
          {property.amenities?.water_24x7 && (
            <span
              className="inline-flex items-center gap-1 rounded-lg bg-sky-50 px-2 py-1 text-sky-800"
              title="24x7 Water"
            >
              <Droplets className="h-3 w-3" /> Water
            </span>
          )}
          {property.amenities?.car_parking && (
            <span
              className="inline-flex items-center gap-1 rounded-lg bg-stone-100 px-2 py-1"
              title="Car Parking"
            >
              <Car className="h-3 w-3" /> Parking
            </span>
          )}
          {property.amenities?.power_backup && (
            <span
              className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-1 text-amber-800"
              title="Power Backup"
            >
              <Zap className="h-3 w-3" /> Backup
            </span>
          )}
        </div>

        <div className="mt-3"><AvailabilityLabel property={property}/></div>
        <div className="mt-4"><PropertyActions id={property.id} slug={property.slug}/></div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-100 pt-3.5 text-xs">
          <span className="inline-flex items-center gap-1 font-medium text-slate-400">
            <Eye className="h-3.5 w-3.5" />
            {property.view_count} views
          </span>
          <Link
            href={`/properties/${property.slug}`}
            className="inline-flex min-h-11 items-center gap-1 rounded-xl bg-brand-700 px-4 py-2.5 font-semibold text-white transition hover:bg-brand-700"
          >
            {t("viewDetails")}
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </article>
  );
}
