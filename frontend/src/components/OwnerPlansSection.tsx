"use client";

import { ArrowRight, CheckCircle2 } from "lucide-react";
import { formatINR } from "@/lib/rayachoti";
import type { OwnerPlan } from "@/lib/types";
import { useAppContext } from "./LanguageProvider";

export function OwnerPlansSection({plans,inDashboard=false,onRetry}:{plans:OwnerPlan[];inDashboard?:boolean;onRetry?:()=>void}) {
  const {lang,t}=useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  return <section id="owner-plans" className="mt-9 scroll-mt-24 sm:mt-12">
    <h2 className="rr-section-title">{t("plansHeading")}</h2>
    <p className="mt-2 text-sm text-slate-600">{t("plansSubheading")}</p>
    {plans.length===0?<div className="rr-surface mt-4 p-4" role="status"><p>{tr("Current plan prices are unavailable.","ప్రస్తుత ప్లాన్ ధరలు అందుబాటులో లేవు.")}</p>{onRetry&&<button type="button" className="rr-button rr-outline mt-3" onClick={onRetry}>{tr("Try again","మళ్లీ ప్రయత్నించండి")}</button>}</div>:
    <div className="mt-5 grid gap-4 lg:grid-cols-3">
      {plans.map(plan=><article key={plan.tier} className="rr-surface flex flex-col p-5">
        <h3 className="text-lg font-bold text-brand-900">{lang==="te"?plan.name_te:plan.name_en}</h3>
        <p className="mt-3 flex flex-wrap items-baseline gap-2"><strong className="text-3xl font-bold">{plan.price_inr===0?tr("Free","ఉచితం"):formatINR(plan.price_inr)}</strong><span className="text-sm text-slate-600">/ {plan.duration_days} {tr("days","రోజులు")}</span></p>
        <ul className="mt-4 flex-1 space-y-3 text-sm text-slate-700">{plan.features.map(feat=><li className="flex gap-2" key={feat}><CheckCircle2 aria-hidden="true" size={17} className="mt-0.5 shrink-0 text-brand-700"/><span>{feat}</span></li>)}</ul>
        <a href={inDashboard?(plan.price_inr===0?"#post-property":"#my-listings"):"/dashboard"} className="rr-button rr-outline mt-5">{plan.price_inr===0?tr("Post free listing","ఉచిత లిస్టింగ్ పోస్ట్ చేయండి"):tr("Choose a listing to upgrade","అప్‌గ్రేడ్ చేయడానికి లిస్టింగ్ ఎంచుకోండి")}<ArrowRight aria-hidden="true" size={16}/></a>
      </article>)}
    </div>}
  </section>;
}
