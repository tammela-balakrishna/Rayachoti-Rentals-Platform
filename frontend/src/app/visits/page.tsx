"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAppContext } from "@/components/LanguageProvider";
import { useAuth } from "@/components/AuthProvider";
import { clientApiFetch } from "@/lib/api";
import { visitButton, visitOutline, visitInput, indiaDate, visitTime, type Slot, type Booking } from "@/lib/visit-ui";
import type { OwnerPropertyStats } from "@/lib/types";

const BASE="/api/v1/property-visits";
export default function VisitsPage(){
  const {user,loading}=useAuth();
  const {lang}=useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  if(loading)return <p role="status" className="p-6 text-center">{tr("Loading…","లోడ్ అవుతోంది…")}</p>;
  if(!user)return <section className="mx-auto max-w-lg space-y-4 rounded-3xl border bg-white p-6 text-center"><h1 className="text-2xl font-bold">{tr("My visits","నా సందర్శనలు")}</h1><Link href="/login?next=%2Fvisits" className={visitButton}>{tr("Sign in","లాగిన్ చేయండి")}</Link></section>;
  if(user.role!=="tenant"&&user.role!=="landlord"&&user.role!=="admin")return <p className="p-6">{tr("Visit scheduling is available to tenant and landlord accounts.","అద్దెదారులు మరియు యజమానులు మాత్రమే సందర్శనలు నిర్వహించగలరు.")}</p>;
  return <VisitManager key={user.id} owner={user.role==="landlord"||user.role==="admin"} userId={user.id}/>;
}

function VisitManager({owner,userId}:{owner:boolean;userId:string}){
  const {lang}=useAppContext();const tr=(en:string,te:string)=>lang==="te"?te:en;
  const [listings,setListings]=useState<OwnerPropertyStats[]>([]);
  const [slots,setSlots]=useState<Slot[]>([]);
  const [bookings,setBookings]=useState<Booking[]>([]);
  const [more,setMore]=useState(false);const [offset,setOffset]=useState(0);
  const [pid,setPid]=useState("");const [date,setDate]=useState(indiaDate);const [time,setTime]=useState("09:00");
  const [busy,setBusy]=useState(false);const [loading,setLoading]=useState(true);const [error,setError]=useState("");const [notice,setNotice]=useState("");
  const load=useCallback(async(signal?:AbortSignal)=>{
    setLoading(true);setError("");
    try {
      const b=await clientApiFetch<{items:Booking[];has_more:boolean}>(BASE+"/bookings?offset="+offset,{signal,cache:"no-store"});
      if(signal?.aborted)return;
      setBookings(b.items||[]);setMore(b.has_more);
      if(owner){const [p,s]=await Promise.all([clientApiFetch<OwnerPropertyStats[]>("/api/v1/properties/me/listings",{signal,cache:"no-store"}),clientApiFetch<Slot[]>(BASE+"/slots",{signal,cache:"no-store"})]);if(!signal?.aborted){setListings(p.filter(row=>row.owner_id===userId));setSlots(s);}}
    } catch(e){if(!signal?.aborted)setError(e instanceof Error?e.message:"Could not load visits.");}finally{if(!signal?.aborted)setLoading(false);}
  },[owner,offset,userId]);
  useEffect(()=>{const c=new AbortController();void load(c.signal);return()=>c.abort();},[load]);
  const mutate=async(path:string,method:string,body?:object)=>{
    setBusy(true);setError("");setNotice("");
    try{await clientApiFetch(path,{method,body:body?JSON.stringify(body):undefined});setNotice(tr("Changes saved.","మార్పులు సేవ్ అయ్యాయి."));await load();}
    catch(e){setError(e instanceof Error?e.message:tr("Could not update visit.","సందర్శన మార్చలేకపోయాము."));}finally{setBusy(false);}
  };
  const labels:Record<string,string>={pending:tr("Awaiting confirmation","నిర్ధారణ కోసం వేచి ఉంది"),confirmed:tr("Confirmed","నిర్ధారించారు"),cancelled:tr("Cancelled","రద్దయింది"),rejected:tr("Declined","తిరస్కరించారు"),completed:tr("Completed","పూర్తయింది"),no_show:tr("No show","హాజరు కాలేదు"),expired:tr("Expired","గడువు ముగిసింది"),unavailable:tr("Listing unavailable","ఆస్తి అందుబాటులో లేదు")};
  const eligible=listings.filter(p=>p.is_active&&(!p.rental_status||p.rental_status==="available"));
  return <section className="space-y-5">
    <div className="flex flex-wrap justify-between gap-3"><div><h1 className="text-2xl font-extrabold text-emerald-950 sm:text-3xl">{owner?tr("Manage property visits","ఆస్తి సందర్శనలు నిర్వహించండి"):tr("My property visits","నా ఆస్తి సందర్శనలు")}</h1><p className="mt-1 text-sm text-slate-600">{tr("All times are Indian Standard Time (IST).","అన్ని సమయాలు భారత కాలమానం (IST).")}</p></div><button className={visitOutline} disabled={loading||busy} onClick={()=>void load()}>{tr("Refresh","రిఫ్రెష్")}</button></div>
    {error&&<p role="alert" className="break-words rounded-xl bg-red-50 p-3 text-sm text-red-900">{error}</p>}{notice&&<p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm">{notice}</p>}
    {!owner&&<Link className={visitButton} href="/visit-plan">{tr("Plan multiple visits","బహుళ సందర్శనల ప్రణాళిక")}</Link>}
    {owner&&<div className="grid gap-4 lg:grid-cols-2">
      <form className="space-y-3 rounded-2xl border bg-white p-4 sm:p-6" onSubmit={e=>{e.preventDefault();void mutate(BASE+"/properties/"+pid+"/slots","POST",{starts_at:date+"T"+time+":00+05:30"});}}>
        <h2 className="text-lg font-bold">{tr("Offer a viewing time","సందర్శన సమయం ఇవ్వండి")}</h2>
        <label className="block text-sm font-semibold">{tr("Property","ఆస్తి")}<select aria-label={tr("Property","ఆస్తి")} required className={visitInput} value={pid} onChange={e=>setPid(e.target.value)}><option value="">{tr("Choose a property","ఆస్తి ఎంచుకోండి")}</option>{eligible.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
        {!eligible.length&&!loading&&<Link href="/dashboard" className="text-sm font-semibold text-emerald-800 underline">{tr("Confirm listing availability first","ముందుగా ఆస్తి అందుబాటు నిర్ధారించండి")}</Link>}
        <div className="grid gap-3 sm:grid-cols-2"><label className="block min-w-0 text-sm font-semibold">{tr("Date","తేదీ")}<input aria-label={tr("Date","తేదీ")} required type="date" className={visitInput} min={indiaDate()} value={date} onChange={e=>setDate(e.target.value)}/></label>
        <label className="block text-sm font-semibold">{tr("Time (30 minutes)","సమయం (30 నిమిషాలు)")}<select aria-label={tr("Time (30 minutes)","సమయం (30 నిమిషాలు)")} className={visitInput} value={time} onChange={e=>setTime(e.target.value)}>{Array.from({length:18},(_,i)=>String(9+Math.floor(i/2)).padStart(2,"0")+":"+(i%2?"30":"00")).map(t=><option key={t}>{t}</option>)}</select></label></div>
        <button className={visitButton} disabled={!pid||busy||loading}>{tr("Add visit time","సందర్శన సమయం జోడించండి")}</button>
      </form>
      <section className="space-y-3 rounded-2xl border bg-white p-4 sm:p-6"><h2 className="text-lg font-bold">{tr("Upcoming offered times","రాబోయే సందర్శన సమయాలు")}</h2>{!slots.length&&<p className="text-sm text-slate-600">{tr("No upcoming times.","రాబోయే సమయాలు లేవు.")}</p>}
      {slots.map(s=><div key={s.id} className="flex flex-wrap items-center justify-between gap-2 border-b pb-2"><div className="min-w-0 break-words"><p className="text-sm font-semibold">{listings.find(p=>p.id===s.property_id)?.title||tr("Property","ఆస్తి")}</p><p className="text-sm">{visitTime(s.starts_at,lang)}</p><p className="text-xs text-slate-600">{s.reserved?tr("Reserved","బుక్ చేశారు"):tr("Open","ఖాళీ")}</p></div><button className={visitOutline} disabled={busy} onClick={()=>{if(window.confirm(tr("Close this slot and cancel any booking?","ఈ సమయాన్ని మరియు బుకింగ్‌ను రద్దు చేయాలా?")))void mutate(BASE+"/slots/"+s.id+"/close","POST");}}>{tr("Close slot","సమయం రద్దు")}</button></div>)}</section>
    </div>}
    <section className="space-y-3"><h2 className="text-lg font-bold">{tr("Visit requests and history","సందర్శన అభ్యర్థనలు మరియు చరిత్ర")}</h2>
    {loading?<p role="status">{tr("Loading visits…","సందర్శనలు లోడ్ అవుతున్నాయి…")}</p>:!bookings.length?<div className="rounded-2xl border bg-white p-5"><p>{tr("No visit requests yet.","ఇంకా సందర్శన అభ్యర్థనలు లేవు.")}</p>{!owner&&<Link href="/" className={visitButton+" mt-3"}>{tr("Browse rentals","అద్దె ఆస్తులు చూడండి")}</Link>}</div>:bookings.map(b=>{
      const future=Date.parse(b.starts_at)>Date.now();
      const btn=(action:string,label:string)=><button type="button" className={visitOutline} disabled={busy} onClick={()=>void mutate(BASE+"/bookings/"+b.id,"PATCH",{action})}>{label}</button>;
      return <article key={b.id} className="space-y-3 rounded-2xl border bg-white p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div className="min-w-0"><h3 className="break-words font-bold">{b.slug?<Link className="text-emerald-800 underline" href={"/properties/"+b.slug}>{b.title}</Link>:b.title||tr("Unavailable listing","అందుబాటులో లేని ఆస్తి")}</h3><p className="text-sm">{visitTime(b.starts_at,lang)}</p>{owner&&b.tenant_name&&<p className="break-words text-sm text-slate-600">{tr("Requested by: ","అభ్యర్థించిన వారు: ")}{b.tenant_name}</p>}</div><span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-900">{labels[b.status]||b.status}</span></div>
      {!owner&&b.status==="confirmed"&&b.slug&&<Link href={"/properties/"+b.slug+"#owner-contact"} className={visitOutline}>{tr("Contact owner for meeting details","సందర్శన వివరాలకు యజమానిని సంప్రదించండి")}</Link>}
      <div className="flex flex-wrap gap-2">{owner&&future&&b.status==="pending"&&btn("confirm",tr("Confirm visit","సందర్శన నిర్ధారించండి"))}{owner&&future&&b.stored_status==="pending"&&btn("reject",tr("Decline","తిరస్కరించండి"))}{future&&["pending","confirmed"].includes(b.stored_status)&&btn("cancel",tr("Cancel visit","సందర్శన రద్దు"))}{owner&&b.ended&&b.stored_status==="confirmed"&&<>{btn("complete",tr("Mark completed","పూర్తయింది"))}{btn("no_show",tr("No show","హాజరు కాలేదు"))}</>}</div></article>;
    })}<div className="flex flex-wrap gap-2">{offset>0&&<button className={visitOutline} disabled={loading||busy} onClick={()=>setOffset(n=>Math.max(0,n-20))}>{tr("Previous","మునుపటి")}</button>}{more&&<button className={visitOutline} disabled={loading||busy} onClick={()=>setOffset(n=>n+20)}>{tr("Next","తదుపరి")}</button>}</div></section>
  </section>;
}

