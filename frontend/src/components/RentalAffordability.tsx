"use client";
import { useState } from "react";
import Link from "next/link";
import { Calculator } from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { estimateRental, type EstimateInput } from "@/lib/rental-estimate";
import { formatINR } from "@/lib/rayachoti";
export function RentalAffordability({rent=0,deposit=0}:{rent?:number;deposit?:number}) {
 const {lang}=useAppContext(); const t=(en:string,te:string)=>lang==="te"?te:en;
 const [values,setValues]=useState<EstimateInput>({rent,deposit,electricity:0,water:0,maintenance:0,moving:0,budget:0});
 const estimate=estimateRental(values);
 const fields:[keyof EstimateInput,string,string][]=[
  ["budget","Monthly housing budget","నెలవారీ గృహ బడ్జెట్"],["rent","Monthly rent","నెల అద్దె"],
  ["deposit","Security deposit","డిపాజిట్"],["electricity","Estimated electricity per month","నెలవారీ విద్యుత్ అంచనా"],
  ["water","Estimated water per month","నెలవారీ నీటి ఖర్చు"],["maintenance","Estimated maintenance per month","నెలవారీ నిర్వహణ ఖర్చు"],
  ["moving","One-time moving expense","ఇల్లు మారే ఖర్చు"]];
 return <section className="rr-surface space-y-4 p-4 sm:p-6" aria-label={t("Rental affordability calculator","అద్దె ఖర్చు అంచనా")}>
  <h2 className="flex items-center gap-2 text-lg font-bold text-brand-900"><Calculator size={20} aria-hidden="true"/>{t("Rental affordability calculator","అద్దె ఖర్చు అంచనా")}</h2>
  <p className="text-sm text-slate-600">{t("Edit the estimates below. Unknown charges start at zero; confirm actual costs with the owner.","మీ అంచనాలను నమోదు చేయండి. తెలియని ఖర్చులు సున్నా నుండి మొదలవుతాయి; అసలు ఖర్చులను యజమానిని అడగండి.")}</p>
  <div className="grid gap-3 sm:grid-cols-2">{fields.map(([key,en,te])=><label key={key} className="min-w-0 text-sm font-semibold">{t(en,te)} (₹)<input className="rr-input mt-1" type="number" min={0} max={10000000} step={1} inputMode="numeric" value={values[key]===0?"":values[key]} placeholder="0" onChange={e=>setValues(old=>({...old,[key]:Math.min(10000000,Math.max(0,Number(e.target.value)||0))}))}/></label>)}</div>
  <div className="grid gap-3 sm:grid-cols-2" aria-live="polite"><div className="rounded-xl bg-brand-50 p-3"><p className="text-sm font-semibold">{t("Estimated monthly cost","నెలవారీ మొత్తం అంచనా")}</p><p data-testid="monthly-estimate" className="break-words text-2xl font-bold text-brand-900">{formatINR(estimate.monthly)}</p></div><div className="rounded-xl border p-3"><p className="text-sm font-semibold">{t("Estimated move-in cost","ఇంట్లో చేరే మొత్తం అంచనా")}</p><p data-testid="initial-estimate" className="break-words text-2xl font-bold">{formatINR(estimate.initial)}</p></div></div>
  {estimate.overBudget&&<p role="status" className="rr-error">{t("Estimated monthly costs exceed your budget.","నెలవారీ ఖర్చులు మీ బడ్జెట్ కంటే ఎక్కువగా ఉన్నాయి.")}</p>}
  {values.budget>0&&estimate.maxSearchRent>0&&<Link className="rr-button rr-primary" href={"/?max_rent="+Math.min(500000,estimate.maxSearchRent)}>{t("Browse rentals within budget","బడ్జెట్‌లోని ఆస్తులను చూడండి")}</Link>}
  <p className="text-xs text-slate-600">{t("Estimate only; includes first month's rent and entered monthly charges, deposit and moving expense. This is not a payment request.","ఇది అంచనా మాత్రమే. మొదటి నెల అద్దె, నమోదు చేసిన ఖర్చులు, డిపాజిట్ మరియు ఇంటి మార్పు ఖర్చును కలిగి ఉంటుంది. ఇది చెల్లింపు అభ్యర్థన కాదు.")}</p>
 </section>;
}
