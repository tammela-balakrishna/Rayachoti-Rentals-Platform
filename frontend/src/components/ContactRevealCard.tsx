"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Lock, MessageCircle, Phone, ShieldCheck } from "lucide-react";
import { clientApiFetch } from "@/lib/api";
import type { ContactRevealResponse } from "@/lib/types";
import { useAppContext } from "./LanguageProvider";

export function ContactRevealCard({
  propertyId,
  propertySlug,
  ownerName,
  isPhoneVerified,
}: {
  propertyId: string;
  propertySlug: string;
  ownerName: string;
  isPhoneVerified: boolean;
}) {
  const { user, t, lang } = useAppContext();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [revealed, setRevealed] = useState<ContactRevealResponse | null>(null);

  const handleReveal = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await clientApiFetch<ContactRevealResponse>(
        `/api/v1/properties/${propertyId}/reveal-contact`,
        {
          method: "POST",
          body: JSON.stringify({ inquiry_type: "whatsapp" }),
        }
      );
      setRevealed(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load owner phone.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-4 shadow-card sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-50 text-base font-extrabold text-brand-700">
            {ownerName.charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {lang === "te" ? "నేరుగా యజమాని" : "Direct Owner"}
            </p>
            <p className="break-words [overflow-wrap:anywhere] text-base font-bold text-slate-900">{ownerName}</p>
          </div>
        </div>
        {isPhoneVerified && (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" /> Verified
          </span>
        )}
      </div>

      {revealed ? (
        <div className="mt-5 space-y-3">
          <div className="rounded-2xl border border-brand-100 bg-brand-50/60 p-4 text-center">
            <p className="text-xs font-medium text-slate-500">{lang === "te" ? "యజమాని మొబైల్ నంబర్" : "Owner Mobile Number"}</p>
            <a
              href={`tel:${revealed.owner_phone}`}
              className="mt-1 inline-flex items-center gap-2 text-xl font-extrabold tracking-tight text-brand-700 hover:underline"
            >
              <Phone className="h-4 w-4" />
              {revealed.owner_phone}
            </a>
          </div>
          <a
            href={revealed.whatsapp_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3.5 text-sm font-bold text-white shadow-sm transition hover:bg-emerald-700"
          >
            <MessageCircle className="h-4 w-4" />
            {lang === "te" ? "వాట్సాప్‌లో మాట్లాడండి" : "Chat on WhatsApp"}
          </a>
        </div>
      ) : user ? (
        <div className="mt-5 space-y-2">
          <button
            type="button"
            disabled={loading}
            onClick={handleReveal}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-700 px-5 py-3.5 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
          >
            <Phone className="h-4 w-4" />
            {loading ? "Revealing Contact..." : t("revealContact")}
          </button>
          {error && <p className="text-center text-xs text-red-600">{error}</p>}
          <p className="text-center text-[11px] text-slate-400">
            {lang === "te" ? "బ్రోకరేజ్ లేదు • నేరుగా యజమానిని సంప్రదించండి" : "Zero brokerage • Direct owner inquiry"}
          </p>
        </div>
      ) : (
        <div className="mt-5 space-y-2.5">
          <Link
            href={`/login?next=${encodeURIComponent("/properties/" + propertySlug + "#owner-contact")}`}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-700 px-5 py-3.5 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600"
          >
            <Lock className="h-4 w-4" />
            {lang === "te" ? "యజమాని ఫోన్ కోసం లాగిన్ చేయండి" : "Sign In to View Owner Phone"}
          </Link>
          <p className="text-center text-[11px] text-slate-500">
            {lang === "te" ? "యజమానుల వివరాల భద్రత కోసం ఉచిత లాగిన్ చేయండి." : "Quick free login protects Rayachoti landlords from broker spam."}
          </p>
        </div>
      )}
    </div>
  );
}
