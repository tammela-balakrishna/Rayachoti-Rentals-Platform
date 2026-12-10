"use client";

import React, { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { BadgeCheck, RotateCcw, Search } from "lucide-react";
import {
  BHK_OPTIONS,
  RAYACHOTI_NEIGHBORHOODS,
  TARGET_TENANT_OPTIONS,
} from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";

export function SearchFilters({
  fixedNeighborhood,
}: {
  fixedNeighborhood?: string;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { lang, t } = useAppContext();

  const [q, setQ] = useState(searchParams.get("q") || "");
  const [neighborhood, setNeighborhood] = useState(
    fixedNeighborhood || searchParams.get("neighborhood") || ""
  );
  const [bhkType, setBhkType] = useState(searchParams.get("bhk_type") || "");
  const [targetTenant, setTargetTenant] = useState(
    searchParams.get("target_tenant") || ""
  );
  const [maxRent, setMaxRent] = useState(searchParams.get("max_rent") || "");
  const [verifiedOnly, setVerifiedOnly] = useState(
    searchParams.get("verified_only") === "true"
  );

  const pushFilters = (overrides?: { bhk?: string; verified?: boolean }) => {
    const nextBhk = overrides?.bhk !== undefined ? overrides.bhk : bhkType;
    const nextVerified =
      overrides?.verified !== undefined ? overrides.verified : verifiedOnly;

    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (!fixedNeighborhood && neighborhood) {
      params.set("neighborhood", neighborhood);
    }
    if (nextBhk) params.set("bhk_type", nextBhk);
    if (targetTenant && targetTenant !== "Any") {
      params.set("target_tenant", targetTenant);
    }
    if (maxRent) params.set("max_rent", maxRent);
    if (nextVerified) params.set("verified_only", "true");

    const basePath = fixedNeighborhood ? window.location.pathname : "/";
    const queryStr = params.toString();
    router.push(queryStr ? `${basePath}?${queryStr}` : basePath);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    pushFilters();
  };

  const handleReset = () => {
    setQ("");
    if (!fixedNeighborhood) setNeighborhood("");
    setBhkType("");
    setTargetTenant("");
    setMaxRent("");
    setVerifiedOnly(false);
    router.push(fixedNeighborhood ? window.location.pathname : "/");
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="relative z-20 rounded-2xl border border-stone-200/90 bg-white p-4 shadow-dock sm:p-5"
    >
      {/* Quick BHK Pills */}
      <div className="mb-3.5 flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => {
            setBhkType("");
            pushFilters({ bhk: "" });
          }}
          className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
            bhkType === ""
              ? "bg-slate-900 text-white"
              : "bg-stone-100 text-slate-600 hover:bg-stone-200"
          }`}
        >
          All Types
        </button>
        {BHK_OPTIONS.map((bhk) => (
          <button
            key={bhk}
            type="button"
            onClick={() => {
              const next = bhkType === bhk ? "" : bhk;
              setBhkType(next);
              pushFilters({ bhk: next });
            }}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              bhkType === bhk
                ? "bg-brand-600 text-white shadow-sm"
                : "bg-stone-100 text-slate-600 hover:bg-stone-200"
            }`}
          >
            {bhk}
          </button>
        ))}
      </div>

      <div className="grid gap-3 md:grid-cols-6">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("searchPlaceholder")}
            className="w-full rounded-xl border border-stone-200 bg-stone-50/70 py-2.5 pl-10 pr-3 text-sm text-slate-900 transition focus:border-brand-600 focus:bg-white focus:outline-none"
          />
        </div>

        {!fixedNeighborhood && (
          <select
            value={neighborhood}
            onChange={(e) => setNeighborhood(e.target.value)}
            className="rounded-xl border border-stone-200 bg-stone-50/70 px-3 py-2.5 text-sm text-slate-900 focus:border-brand-600 focus:bg-white focus:outline-none"
          >
            <option value="">{t("allNeighborhoods")}</option>
            {RAYACHOTI_NEIGHBORHOODS.map((area) => (
              <option key={area.slug} value={area.nameEn}>
                {lang === "te" ? `${area.nameTe} (${area.nameEn})` : area.nameEn}
              </option>
            ))}
          </select>
        )}

        <select
          value={bhkType}
          onChange={(e) => setBhkType(e.target.value)}
          className="rounded-xl border border-stone-200 bg-stone-50/70 px-3 py-2.5 text-sm text-slate-900 focus:border-brand-600 focus:bg-white focus:outline-none"
        >
          <option value="">{t("allBhk")}</option>
          {BHK_OPTIONS.map((bhk) => (
            <option key={bhk} value={bhk}>
              {bhk}
            </option>
          ))}
        </select>

        <select
          value={targetTenant}
          onChange={(e) => setTargetTenant(e.target.value)}
          className="rounded-xl border border-stone-200 bg-stone-50/70 px-3 py-2.5 text-sm text-slate-900 focus:border-brand-600 focus:bg-white focus:outline-none"
        >
          <option value="">{t("allTenants")}</option>
          {TARGET_TENANT_OPTIONS.filter((x) => x !== "Any").map((tenant) => (
            <option key={tenant} value={tenant}>
              {tenant}
            </option>
          ))}
        </select>

        <input
          type="number"
          min={1000}
          step={500}
          value={maxRent}
          onChange={(e) => setMaxRent(e.target.value)}
          placeholder={t("maxRentPlaceholder")}
          className="rounded-xl border border-stone-200 bg-stone-50/70 px-3 py-2.5 text-sm text-slate-900 focus:border-brand-600 focus:bg-white focus:outline-none"
        />
      </div>

      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-3">
        <button
          type="button"
          onClick={() => {
            const next = !verifiedOnly;
            setVerifiedOnly(next);
            pushFilters({ verified: next });
          }}
          className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
            verifiedOnly
              ? "border-emerald-600 bg-emerald-50 text-emerald-800"
              : "border-stone-200 bg-white text-slate-600 hover:bg-stone-50"
          }`}
        >
          <BadgeCheck
            className={`h-3.5 w-3.5 ${
              verifiedOnly ? "text-emerald-600" : "text-slate-400"
            }`}
          />
          {t("verifiedOnly")}
        </button>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 rounded-full border border-stone-200 px-4 py-2 text-xs font-semibold text-slate-600 transition hover:bg-stone-100"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            {t("resetBtn")}
          </button>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-full bg-brand-700 px-5 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-brand-600"
          >
            <Search className="h-3.5 w-3.5" />
            {t("searchBtn")}
          </button>
        </div>
      </div>
    </form>
  );
}
