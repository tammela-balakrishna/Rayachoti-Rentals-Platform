"use client";

import Link from "next/link";
import { ArrowRight, BadgeCheck, MapPin, Plus, Search, ShieldCheck } from "lucide-react";
import { RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";

export function HomeBanner({ totalListings, verifiedListings }: { totalListings?: number; verifiedListings?: number }) {
  const { lang, user } = useAppContext();
  const tr = (en: string, te: string) => lang === "te" ? te : en;
  const showOwnerAction = !user || user.role === "landlord" || user.role === "admin";
  return (
    <section className="overflow-hidden rounded-2xl bg-brand-900 p-3.5 text-white sm:p-7 lg:px-9 lg:py-8">
      <div className="flex flex-wrap items-center gap-2 text-sm font-semibold text-emerald-100">
        <MapPin aria-hidden="true" size={16}/>{tr("Rayachoti, Andhra Pradesh","రాయచోటి, ఆంధ్రప్రదేశ్")}
      </div>
      <div className="mt-2 grid items-center gap-2 sm:gap-4 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="min-w-0">
          <h1 className="max-w-3xl text-[1.55rem] font-bold leading-tight tracking-tight sm:text-4xl lg:text-[2.65rem]">
            {tr("Find your next home in Rayachoti","రాయచోటిలో మీ తదుపరి అద్దె ఇంటిని వెతకండి")}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-emerald-100 sm:text-base">{tr("Houses, rooms & shops. Direct owners, zero brokerage.","ఇళ్లు, గదులు, షాపులు. నేరుగా యజమానులతో, బ్రోకరేజ్ లేకుండా.")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 lg:justify-end">
          <a href="#rental-search" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 text-sm font-bold text-brand-900"><Search size={17} aria-hidden="true"/>{tr("Find a rental","అద్దె ఆస్తి వెతకండి")}</a>
          {showOwnerAction && <Link href="/dashboard" className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-white/40 px-4 text-sm font-semibold hover:bg-white/10"><Plus size={17} aria-hidden="true"/>{tr("List property","ఆస్తి నమోదు")}</Link>}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-emerald-700/70 pt-2 sm:mt-4 sm:pt-3 text-sm text-emerald-100">
        {totalListings === undefined ? <span>{tr("Listing count unavailable","ఆస్తుల సంఖ్య అందుబాటులో లేదు")}</span> : <span><strong className="font-semibold text-white">{totalListings}</strong> {tr("Matching rental listings","సరిపోలే అద్దె లిస్టింగ్స్")}</span>}
        {verifiedListings !== undefined && <span className="inline-flex items-center gap-1.5"><BadgeCheck size={16} aria-hidden="true"/>{verifiedListings} {tr("field verified","ఫీల్డ్ ధృవీకరణ పొందినవి")}</span>}
        <span className="hidden items-center gap-1.5 sm:inline-flex"><ShieldCheck size={16} aria-hidden="true"/>{tr("Direct owner contact","యజమానితో నేరుగా సంప్రదింపు")}</span>
      </div>
    </section>
  );
}

export function LocalityExplorer() {
  const { lang } = useAppContext();
  return <section aria-labelledby="locality-title" className="rr-surface mt-7 p-4 sm:p-6">
    <h2 id="locality-title" className="text-lg font-bold text-slate-900">{lang === "te" ? "ప్రాంతం వారీగా అద్దెలు" : "Browse by locality"}</h2>
    <div className="mt-3 grid min-w-0 grid-cols-1 gap-2 min-[360px]:grid-cols-2 sm:grid-cols-3 lg:grid-cols-4">
      {RAYACHOTI_NEIGHBORHOODS.map(area => <Link key={area.slug} href={`/rentals/rayachoti/${area.slug}`} className="flex min-h-11 min-w-0 items-center justify-between gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:border-brand-500 hover:bg-brand-50">
        <span className="flex min-w-0 items-center gap-2"><MapPin size={16} className="shrink-0 text-brand-600" aria-hidden="true"/><span className="min-w-0 [overflow-wrap:anywhere]">{lang === "te" ? area.nameTe : area.nameEn}</span></span><ArrowRight size={15} className="hidden shrink-0 text-brand-600 sm:block" aria-hidden="true"/>
      </Link>)}
    </div>
  </section>;
}
