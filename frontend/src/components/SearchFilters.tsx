"use client";

import { useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { BadgeCheck, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { AMENITY_KEYS, BHK_OPTIONS, FURNISHING_OPTIONS, RAYACHOTI_NEIGHBORHOODS, TARGET_TENANT_OPTIONS, rentalTypeLabel } from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";
import type { BHKType } from "@/lib/types";

const inputClass = "w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-3 text-sm text-slate-900 focus:border-brand-600 focus:bg-white focus:outline-none";

export function SearchFilters({ fixedNeighborhood }: { fixedNeighborhood?: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { lang, t } = useAppContext();
  const tr = (en: string, te: string) => lang === "te" ? te : en;
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [neighborhood, setNeighborhood] = useState(fixedNeighborhood || searchParams.get("neighborhood") || "");
  const [bhkType, setBhkType] = useState(searchParams.get("bhk_type") || "");
  const [targetTenant, setTargetTenant] = useState(searchParams.get("target_tenant") || "");
  const [maxRent, setMaxRent] = useState(searchParams.get("max_rent") || "");
  const [minRent, setMinRent] = useState(searchParams.get("min_rent") || "");
  const [maxMoveIn, setMaxMoveIn] = useState(searchParams.get("max_move_in") || "");
  const [furnishing, setFurnishing] = useState(searchParams.get("furnishing") || "");
  const [upcoming, setUpcoming] = useState(searchParams.get("upcoming_days") || "");
  const [sort, setSort] = useState(searchParams.get("sort_by") || "recommended");
  const [amenities, setAmenities] = useState<string[]>(searchParams.getAll("amenity").flatMap(x => x.split(",")).filter(x => AMENITY_KEYS.some(a => a.key === x)));
  const [verifiedOnly, setVerifiedOnly] = useState(searchParams.get("verified_only") === "true");
  const [error, setError] = useState("");

  const pushFilters = (overrides?: { bhk?: string; verified?: boolean }) => {
    if ([minRent,maxRent,maxMoveIn].some(v => v && (!/^\d+$/.test(v) || !Number.isSafeInteger(Number(v))))) {
      setError(tr("Enter valid non-negative whole amounts.", "చెల్లుబాటు అయ్యే మొత్తాలను నమోదు చేయండి."));
      setFiltersOpen(true); return false;
    }
    if (minRent && maxRent && Number(minRent) > Number(maxRent)) {
      setError(tr("Minimum rent cannot exceed maximum rent.", "కనిష్ట అద్దె గరిష్ట అద్దె కంటే ఎక్కువ ఉండకూడదు."));
      setFiltersOpen(true); return false;
    }
    setError("");
    const nextBhk = overrides?.bhk ?? bhkType;
    const nextVerified = overrides?.verified ?? verifiedOnly;
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (!fixedNeighborhood && neighborhood) params.set("neighborhood", neighborhood);
    if (nextBhk) params.set("bhk_type", nextBhk);
    if (targetTenant && targetTenant !== "Any") params.set("target_tenant", targetTenant);
    if (maxRent) params.set("max_rent", maxRent);
    if (minRent) params.set("min_rent", minRent);
    if (maxMoveIn) params.set("max_move_in", maxMoveIn);
    if (furnishing) params.set("furnishing", furnishing);
    if (upcoming) params.set("upcoming_days", upcoming);
    if (sort !== "recommended") params.set("sort_by", sort);
    if (amenities.length) params.set("amenity", [...new Set(amenities)].join(","));
    if (nextVerified) params.set("verified_only", "true");
    const basePath = fixedNeighborhood ? window.location.pathname : "/";
    router.push(params.size ? `${basePath}?${params}` : basePath);
    return true;
  };
  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (pushFilters()) setFiltersOpen(false);
  }
  function reset() {
    setQ(""); if (!fixedNeighborhood) setNeighborhood("");
    setBhkType(""); setTargetTenant(""); setMaxRent(""); setMinRent(""); setMaxMoveIn("");
    setFurnishing(""); setSort("recommended"); setUpcoming(""); setAmenities([]); setVerifiedOnly(false);
    setError(""); setFiltersOpen(false);
    router.push(fixedNeighborhood ? window.location.pathname : "/");
  }
  const sorts = [
    ["recommended",tr("Recommended","సిఫార్సు")],
    ["rent_asc",tr("Rent: low to high","అద్దె: తక్కువ నుండి ఎక్కువ")],
    ["rent_desc",tr("Rent: high to low","అద్దె: ఎక్కువ నుండి తక్కువ")],
    ["confirmed_recently",tr("Recently owner-confirmed","ఇటీవల యజమాని నిర్ధారించినవి")],
    ["newest",tr("Newest first","కొత్తవి ముందుగా")],
    ["move_in_asc",tr("Rent + deposit: low to high","అద్దె + డిపాజిట్: తక్కువ నుండి ఎక్కువ")],
  ];
  const count = [minRent,maxRent,maxMoveIn,furnishing,targetTenant,neighborhood && !fixedNeighborhood,sort !== "recommended"].filter(Boolean).length + amenities.length;
  return (
    <form onSubmit={handleSubmit} className="relative z-20 rounded-3xl border border-slate-200/90 bg-white p-3 shadow-dock sm:p-5">
      <div role="region" className="no-scrollbar mb-3 flex items-center gap-1.5 overflow-x-auto sm:flex-wrap" aria-label={tr("Rental types","అద్దె రకాలు")}>
        {["", ...BHK_OPTIONS].map(type => (
          <button key={type || "all"} type="button" aria-pressed={bhkType === type}
            onClick={() => {const next = type === bhkType ? "" : type; if(pushFilters({bhk:next})) setBhkType(next);}}
            className={`min-h-10 shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition ${bhkType === type ? "bg-brand-700 text-white" : "bg-stone-100 text-slate-600 hover:bg-stone-200"}`}>
            {type ? rentalTypeLabel(type as BHKType, lang) : tr("All Types","అన్ని రకాలు")}
          </button>
        ))}
      </div>
      <div className="grid min-w-0 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative min-w-0 sm:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
          <input className={inputClass + " pl-10"} maxLength={120} type="text" value={q} onChange={e=>setQ(e.target.value)} placeholder={t("searchPlaceholder")} aria-label={t("searchPlaceholder")} />
        </div>
        {!fixedNeighborhood && <select className={inputClass} value={neighborhood} onChange={e=>setNeighborhood(e.target.value)} aria-label={t("allNeighborhoods")}>
          <option value="">{t("allNeighborhoods")}</option>
          {neighborhood && !RAYACHOTI_NEIGHBORHOODS.some(n=>n.nameEn===neighborhood) && <option value={neighborhood}>{neighborhood}</option>}
          {RAYACHOTI_NEIGHBORHOODS.map(area => <option key={area.slug} value={area.nameEn}>{lang==="te" ? area.nameTe : area.nameEn}</option>)}
        </select>}
        <button type="button" aria-label={tr("Filters","ఫిల్టర్లు")} aria-controls="advanced-filters" aria-expanded={filtersOpen}
          onClick={()=>setFiltersOpen(v=>!v)} className="flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 text-sm font-semibold text-slate-700">
          <SlidersHorizontal className="h-4 w-4"/> {tr("Filters","ఫిల్టర్లు")}{count>0 && <span className="rounded-full bg-emerald-100 px-2 text-xs text-emerald-800">{count}</span>}
        </button>
      </div>
      <label className="mt-3 block text-xs font-semibold text-slate-700">{tr("Availability","అందుబాటు")}
        <select aria-label={tr("Availability","అందుబాటు")} className={inputClass+" mt-1"} value={upcoming} onChange={e=>setUpcoming(e.target.value)}>
          <option value="">{tr("Available now","ఇప్పుడు అందుబాటులో")}</option>
          {[7,15,30,60].map(days=><option key={days} value={days}>{tr("Expected within ","రాబోయే ")+days+tr(" days"," రోజుల్లో")}</option>)}
        </select>
      </label>
      <div id="advanced-filters" className={`${filtersOpen ? "grid" : "hidden"} mt-3 gap-3 sm:grid-cols-2 lg:grid-cols-3`}>
        <label className="min-w-0 text-xs font-semibold text-slate-700">{t("maxRentPlaceholder")}<input className={inputClass+" mt-1"} type="number" min={0} step={1} value={maxRent} onChange={e=>setMaxRent(e.target.value)} /></label>
        <label className="min-w-0 text-xs font-semibold text-slate-700">{tr("Minimum rent (₹)","కనిష్ట అద్దె (₹)")}<input className={inputClass+" mt-1"} type="number" min={0} step={1} value={minRent} onChange={e=>setMinRent(e.target.value)}/></label>
        <label className="min-w-0 text-xs font-semibold text-slate-700">{tr("Maximum rent + deposit (₹)","గరిష్ట అద్దె + డిపాజిట్ (₹)")}<input className={inputClass+" mt-1"} type="number" min={0} step={1} value={maxMoveIn} onChange={e=>setMaxMoveIn(e.target.value)}/></label>
        <select className={inputClass} value={targetTenant} onChange={e=>setTargetTenant(e.target.value)} aria-label={t("allTenants")}>
          <option value="">{t("allTenants")}</option>
          {TARGET_TENANT_OPTIONS.filter(x=>x!=="Any").map(x=><option key={x} value={x}>{lang==="te"?({Family:"కుటుంబం",Bachelors:"బ్యాచిలర్లు",Students:"విద్యార్థులు",Any:"ఎవరైనా"}[x]):x}</option>)}
        </select>
        <select className={inputClass} value={furnishing} onChange={e=>setFurnishing(e.target.value)} aria-label={tr("Furnishing","ఫర్నిషింగ్")}>
          <option value="">{tr("Any furnishing","ఏదైనా ఫర్నిషింగ్")}</option>
          {FURNISHING_OPTIONS.map(x=><option key={x} value={x}>{lang==="te"?({"Unfurnished":"ఫర్నిచర్ లేదు","Semi-Furnished":"కొంత ఫర్నిచర్","Fully Furnished":"పూర్తి ఫర్నిచర్"}[x]):x}</option>)}
        </select>
        <select className={inputClass} value={sort} onChange={e=>setSort(e.target.value)} aria-label={tr("Sort by","క్రమం")}>
          {sorts.map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select>
        <fieldset className="min-w-0 sm:col-span-2 lg:col-span-3">
          <legend className="mb-2 text-xs font-semibold text-slate-700">{tr("Required amenities","కావలసిన సౌకర్యాలు")}</legend>
          <div className="flex flex-wrap gap-2">
            {AMENITY_KEYS.map(a=><label key={a.key} className="flex min-h-11 items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-700">
              <input type="checkbox" checked={amenities.includes(a.key)} onChange={e=>setAmenities(previous=>e.target.checked?[...previous,a.key]:previous.filter(x=>x!==a.key))} className="h-4 w-4 accent-emerald-700"/>
              {lang==="te"?a.labelTe:a.labelEn}
            </label>)}
          </div>
        </fieldset>
      </div>
      {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-xs text-red-700">{error}</p>}
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-3">
        <button type="button" aria-pressed={verifiedOnly} onClick={()=>{const next=!verifiedOnly;if(pushFilters({verified:next}))setVerifiedOnly(next);}}
          className={`inline-flex min-h-11 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${verifiedOnly?"border-emerald-600 bg-emerald-50 text-emerald-800":"border-slate-200 bg-white text-slate-600"}`}>
          <BadgeCheck className="h-3.5 w-3.5"/>{t("verifiedOnly")}
        </button>
        <div className="flex w-full items-center gap-2 sm:w-auto">
          <button type="button" onClick={reset} className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600"><RotateCcw className="h-3.5 w-3.5"/>{t("resetBtn")}</button>
          <button type="submit" className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-brand-700 px-4 py-3 text-sm font-bold text-white shadow-sm sm:flex-none sm:px-6"><Search className="h-3.5 w-3.5"/>{t("searchBtn")}</button>
        </div>
      </div>
    </form>
  );
}
