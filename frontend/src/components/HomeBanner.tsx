"use client";

import Link from "next/link";
import {
  ArrowRight,
  BadgeCheck,
  Building,
  MapPin,
  PhoneCall,
  Sparkles,
} from "lucide-react";
import { RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";

export function HomeBanner({ totalListings, verifiedListings }: { totalListings?: number; verifiedListings?: number }) {
  const { lang, t, user } = useAppContext();
  const showOwnerAction =
    !user || user.role === "landlord" || user.role === "admin";

  return (
    <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-900 via-brand-700 to-slate-900 px-4 pb-6 pt-6 sm:pb-14 sm:pt-10 text-white shadow-xl sm:px-10 lg:px-12 lg:pb-20 lg:pt-16">
      <div className="hero-grid-pattern pointer-events-none absolute inset-0 opacity-60" />
      <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-saffron-400/20 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-emerald-400/15 blur-3xl" />

      <div className="relative z-10 grid items-center gap-5 sm:gap-8 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-7">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-white/10 px-3.5 py-1 text-xs font-semibold text-saffron-100 backdrop-blur">
            <Sparkles className="h-3.5 w-3.5 text-saffron-400" />
            {t("heroBadge")}
          </span>

          <h1 className="mt-3 text-2xl font-extrabold leading-[1.15] tracking-tight sm:text-4xl lg:text-5xl">
            {t("heroTitle")}
          </h1>

          <p className="mt-3.5 max-w-2xl text-sm leading-relaxed text-brand-100 sm:text-base">
            {t("heroSubtitle")}
          </p>

          <div className="mt-5 grid grid-cols-1 gap-2 min-[375px]:grid-cols-2 sm:flex sm:flex-row sm:flex-wrap sm:items-center">
            <a
              href="#listings-grid"
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-white px-3 py-3 text-sm font-bold sm:px-6 text-slate-950 shadow-md transition hover:bg-brand-100"
            >
              {t("browseHomes")}
              <ArrowRight className="h-4 w-4" />
            </a>
            {showOwnerAction && (
              <Link
                href="/dashboard"
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full border border-white/25 bg-white/10 px-3 py-2.5 text-sm font-semibold sm:px-5 text-white backdrop-blur transition hover:bg-white/20"
              >
                {t("listProperty")}
              </Link>
            )}
          </div>
        </div>

        {/* Highlight Spotlight Card */}
        <div className="min-w-0 lg:col-span-5">
          <div className="rounded-3xl border border-white/15 bg-white/10 p-3 sm:p-6 backdrop-blur-md">
            <div className="flex items-center justify-between border-b border-white/15 pb-3">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-100">
                  Rayachoti Marketplace
                </p>
                <p className="text-lg font-extrabold text-white">
                  {totalListings === undefined
                    ? (lang === "te" ? "ఆస్తుల సంఖ్య అందుబాటులో లేదు" : "Listing count unavailable")
                    : `${totalListings} ${lang === "te" ? "అందుబాటులో ఉన్న లిస్టింగ్స్" : "Matching rental listings"}`}
                </p>
                {verifiedListings !== undefined && <p className="text-xs text-brand-100">{verifiedListings} {lang === "te" ? "ఫీల్డ్ ధృవీకరణ పొందినవి" : "field verified"}</p>}
              </div>
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-300">
                <BadgeCheck className="h-5 w-5" />
              </span>
            </div>

            <div className="mt-3 grid grid-cols-3 gap-1.5 sm:mt-4 sm:gap-3 text-center">
              <div className="min-w-0 rounded-xl bg-white/10 p-1.5 sm:p-3">
                <Building className="mx-auto h-4 w-4 text-saffron-400" />
                <p className="mt-1.5 text-xs font-bold text-white">12 Zones</p>
                <p className="text-[10px] text-brand-100">Rayachoti Town</p>
              </div>
              <div className="min-w-0 rounded-xl bg-white/10 p-1.5 sm:p-3">
                <BadgeCheck className="mx-auto h-4 w-4 text-emerald-300" />
                <p className="mt-1.5 text-xs font-bold text-white">Field Visit</p>
                <p className="text-[10px] text-brand-100">Bala Tech Team</p>
              </div>
              <div className="min-w-0 rounded-xl bg-white/10 p-1.5 sm:p-3">
                <PhoneCall className="mx-auto h-4 w-4 text-sky-300" />
                <p className="mt-1.5 text-xs font-bold text-white">0% Fee</p>
                <p className="text-[10px] text-brand-100">Direct Owners</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Scrollable Neighborhood Explorer */}
      <div className="relative z-10 mt-5 sm:mt-8">
        <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-brand-200">
          {lang === "te"
            ? "ప్రముఖ రాయచోటి ప్రాంతాలు"
            : "Popular Rayachoti Colonies & Corridors"}
        </p>
        <div role="region" aria-label={lang === "te" ? "ప్రముఖ ప్రాంతాలు" : "Popular localities"} className="no-scrollbar flex gap-2 overflow-x-auto pb-1">
          {RAYACHOTI_NEIGHBORHOODS.map((area) => (
            <Link
              key={area.slug}
              href={`/rentals/rayachoti/${area.slug}`}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-white/15 bg-white/10 min-h-10 px-3.5 py-1.5 text-xs font-medium text-white transition hover:border-saffron-400/60 hover:bg-white/20"
            >
              <MapPin className="h-3 w-3 text-saffron-400" />
              {lang === "te" ? area.nameTe : area.nameEn}
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
