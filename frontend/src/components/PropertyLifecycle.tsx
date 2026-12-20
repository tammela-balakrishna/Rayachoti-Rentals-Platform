"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { useAppContext } from "./LanguageProvider";
import { useAuth } from "./AuthProvider";
import { clientApiFetch } from "@/lib/api";
import { formatINR } from "@/lib/rayachoti";
import { visitButton, visitOutline, visitTime } from "./VisitScheduling";

export function UpcomingInterest({id}:{id:string}){
  const {user,loading}=useAuth();const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  const [subscribed,setSubscribed]=useState(false);const [ready,setReady]=useState(false);const [busy,setBusy]=useState(false);const [message,setMessage]=useState("");
  useEffect(()=>{setReady(false);if(user?.role!=="tenant")return;const controller=new AbortController();
    clientApiFetch<{subscribed:boolean}>("/api/v1/properties/"+id+"/interest",{signal:controller.signal,cache:"no-store"})
      .then(r=>{if(!controller.signal.aborted){setSubscribed(r.subscribed);setReady(true);}}).catch(()=>{if(!controller.signal.aborted)setMessage(tr("Could not load alert preference.","అలర్ట్ వివరాలు లోడ్ కాలేదు."));});
    return ()=>controller.abort();
  },[id,user?.id,user?.role,lang]);
  if(loading||user&&user.role!=="tenant")return null;
  return <section className="rounded-2xl border border-blue-200 bg-blue-50 p-4 space-y-2">
    <h2 className="font-bold text-blue-950">{tr("Interested in this upcoming vacancy?","త్వరలో ఖాళీ అయ్యే ఈ ఇంటిపై ఆసక్తి ఉందా?")}</h2>
    <p className="text-sm text-blue-900">{tr("Get an in-app alert after the owner explicitly confirms the property is vacant. The expected date is not a guarantee.","ఇల్లు ఖాళీ అయిందని యజమాని నిర్ధారించిన తర్వాత అలర్ట్ పొందండి. అంచనా తేదీ హామీ కాదు.")}</p>
    {!user?<Link href={"/login?next="+encodeURIComponent("/properties/"+id)} className={visitButton}>{tr("Sign in for availability alert","అలర్ట్ కోసం లాగిన్ చేయండి")}</Link>:<button className={visitOutline} disabled={!ready||busy} onClick={async()=>{setBusy(true);setMessage("");try{const r=await clientApiFetch<{subscribed:boolean}>("/api/v1/properties/"+id+"/interest",{method:subscribed?"DELETE":"PUT"});setSubscribed(r.subscribed);setMessage(r.subscribed?tr("Alert enabled.","అలర్ట్ ప్రారంభమైంది."):tr("Alert stopped.","అలర్ట్ ఆపబడింది."));}catch(e){setMessage(e instanceof Error?e.message:tr("Unable to save.","సేవ్ కాలేదు."));}finally{setBusy(false);}}}>{subscribed?tr("Stop alert","అలర్ట్ ఆపండి"):tr("Notify me when available","అందుబాటులో ఉన్నప్పుడు తెలియజేయండి")}</button>}
    {message&&<p role="status" className="text-sm">{message}</p>}
  </section>;
}

type HistoryItem={id:string;event_type:string;created_at:string;rent_amount:number;rental_status:string;upcoming:boolean;active:boolean;available_from:string|null;confirmed_at:string|null;verified:boolean};
const labels:Record<string,[string,string]>={created:["Listing created","ప్రకటన సృష్టించబడింది"],rent_changed:["Rent changed","అద్దె మారింది"],availability_confirmed:["Owner updated availability","యజమాని అందుబాటు నవీకరించారు"],availability_changed:["Availability changed","అందుబాటు మారింది"],activated:["Listing activated","ప్రకటన ప్రారంభమైంది"],deactivated:["Listing paused","ప్రకటన నిలిపివేయబడింది"],inspection_updated:["Inspection updated","తనిఖీ నవీకరించబడింది"]};
export function PropertyHistory({id}:{id:string}){
  const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  const [items,setItems]=useState<HistoryItem[]>([]);const [loaded,setLoaded]=useState(false);const [more,setMore]=useState(false);const [busy,setBusy]=useState(false);const [error,setError]=useState("");const [created,setCreated]=useState("");const [observed,setObserved]=useState<number|null>(null);const [periods,setPeriods]=useState<number>(0);
  async function load(reset=false){setBusy(true);setError("");try{const r=await clientApiFetch<{items:HistoryItem[];has_more:boolean;created_at:string;observed_days:number|null;observed_period_count:number}>("/api/v1/properties/"+id+"/history?offset="+(reset?0:items.length),{cache:"no-store"});setItems(old=>reset?r.items:[...old,...r.items]);setCreated(r.created_at);setObserved(r.observed_days??null);setPeriods(r.observed_period_count??0);setMore(r.has_more);setLoaded(true);}catch(e){setError(e instanceof Error?e.message:tr("Could not load history.","చరిత్ర లోడ్ కాలేదు."));}finally{setBusy(false);}}
  return <details className="mt-3 rounded-xl border p-3" onToggle={e=>{if(e.currentTarget.open&&!loaded&&!busy)void load(true);}}>
    <summary className="cursor-pointer font-semibold text-emerald-900">{tr("Property timeline","ఆస్తి చరిత్ర")}</summary>
    <div className="mt-3 space-y-2">{created&&<p className="text-xs text-slate-600">{tr("Original listing created: ","మొదటి ప్రకటన తేదీ: ")}{visitTime(created,lang)}</p>}
    {loaded&&<p className="text-xs text-slate-600">{tr("Observed days available (since tracking began): ","నమోదైన అందుబాటు రోజులు: ")}{observed===null?"—":observed} · {periods} {tr("recorded listing periods","నమోదైన లిస్టింగ్ వ్యవధులు")}</p>}
    {busy&&<p role="status">{tr("Loading…","లోడ్ అవుతోంది…")}</p>}{error&&<p role="alert">{error} <button className={visitOutline} onClick={()=>void load(!loaded)}>{tr("Retry","మళ్లీ")}</button></p>}
    {loaded&&items.length===0&&<p className="text-sm text-slate-600">{tr("No recorded lifecycle events yet. Older changes are not reconstructed.","ఇంకా చరిత్ర నమోదు కాలేదు. పాత మార్పులు ఊహించబడవు.")}</p>}
    {items.map(i=><article key={i.id} className="rounded-lg bg-slate-50 p-3 text-sm"><p className="font-semibold">{labels[i.event_type]?.[lang==="te"?1:0]||i.event_type}</p><p className="text-xs text-slate-600">{visitTime(i.created_at,lang)}</p><p>{formatINR(i.rent_amount)} · {i.upcoming?tr("Upcoming","త్వరలో"):i.rental_status==="rented"?tr("Rented","అద్దెకు ఇచ్చారు"):i.active?tr("Active","సక్రియంగా ఉంది"):tr("Paused","నిలిపివేయబడింది")}{i.available_from?" · "+i.available_from:""}</p></article>)}
    {more&&<button className={visitOutline} disabled={busy} onClick={()=>void load()}>{tr("Load more","మరిన్ని చూడండి")}</button>}
    </div>
  </details>;
}
