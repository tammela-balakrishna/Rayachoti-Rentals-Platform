"use client";

import { useAppContext } from "./LanguageProvider";
import type { PropertySummary } from "@/lib/types";
import { indiaDate, visitTime } from "@/lib/visit-ui";

export function AvailabilityLabel({ property }: { property: PropertySummary }) {
  const { lang } = useAppContext();
  const tr = (en:string,te:string) => lang==="te"?te:en;
  const future = property.available_from && property.available_from > indiaDate();
  const stale = !property.availability_confirmed_at || !property.availability_expires_at ||
    Date.parse(property.availability_expires_at)<=Date.now() ||
    Boolean(property.plan_expires_at && Date.parse(property.plan_expires_at)<=Date.now());
  const state = property.rental_status==="rented" ? "rented" :
    property.rental_status==="temporarily_unavailable" || !property.is_active ? "unavailable" :
    stale ? "confirmation_pending" :
    property.availability_state==="upcoming" && !future ? "confirmation_pending" :
    property.availability_state || (future?"upcoming":"available_now");
  const label = state==="rented" ? tr("Rented","అద్దెకు ఇచ్చారు") :
    state==="unavailable" ? tr("Unavailable","అందుబాటులో లేదు") :
    state==="confirmation_pending" ? tr("Confirmation pending","నిర్ధారణ పెండింగ్") :
    state==="upcoming" ? tr("Expected from ","అంచనా తేదీ: ")+(property.available_from || "") :
    tr("Available now","ఇప్పుడు అందుబాటులో");
  return <div className="space-y-1"><span className={"inline-block break-words rounded-lg px-2 py-1 text-xs font-semibold "+(state==="available_now"?"bg-emerald-50 text-emerald-900":state==="upcoming"?"bg-blue-50 text-blue-900":"bg-amber-50 text-amber-900")}>{label}</span>
    {property.availability_confirmed_at && (state==="available_now"||state==="upcoming") && <p className="text-xs text-slate-600">{tr("Owner updated: ","యజమాని నవీకరణ: ")}{visitTime(property.availability_confirmed_at,lang)}</p>}
  </div>;
}

