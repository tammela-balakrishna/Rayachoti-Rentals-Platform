"use client";

import Link from "next/link";
import { useAppContext } from "@/components/LanguageProvider";
import { useAuth } from "@/components/AuthProvider";
import { RentalChat, buttonClass, primary } from "@/components/RentalChat";

export default function AssistantPage() {
  const {lang}=useAppContext();const {user,loading}=useAuth();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  const eligible=user&&(user.role==="tenant"||user.role==="landlord");
  return <div className="mx-auto max-w-3xl min-w-0 space-y-4">
    <header><h1 className="text-2xl font-extrabold text-emerald-950 sm:text-3xl">{tr("Ask Rayachoti Rentals","రాయచోటి రెంటల్స్‌ను అడగండి")}</h1>
      <p className="mt-1 text-sm text-slate-600">{tr("Find available houses, rooms and shops or ask how to use the platform.","లభ్యమైన ఇళ్లు, గదులు, షాపులు వెతకండి లేదా ప్లాట్‌ఫామ్ గురించి అడగండి.")}</p></header>
    {loading?<p role="status">{tr("Loading…","లోడ్ అవుతోంది…")}</p>:eligible?<RentalChat key={user.id}/>:<section className="space-y-3 rounded-2xl border bg-white p-5"><h2 className="font-bold">{tr("Sign in to use the rental assistant","అద్దె సహాయకుడి కోసం లాగిన్ చేయండి")}</h2>
      <p className="text-sm text-slate-600">{tr("Tenant and landlord accounts can use the assistant. Everyone can browse rentals without signing in.","అద్దెదారులు, యజమానులు సహాయకుడిని ఉపయోగించవచ్చు. అందరూ లాగిన్ లేకుండా ఆస్తులను చూడవచ్చు.")}</p>
      {!user&&<Link className={primary} href="/login?next=%2Fassistant">{tr("Sign in","లాగిన్")}</Link>} <Link className={buttonClass} href="/">{tr("Browse rentals","ఆస్తులు చూడండి")}</Link></section>}
  </div>;
}
