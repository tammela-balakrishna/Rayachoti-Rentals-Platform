"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CalendarDays } from "lucide-react";
import { useAuth } from "./AuthProvider";
import { useAppContext } from "./LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import type { PropertySummary } from "@/lib/types";

export type Slot = { id: string; property_id: string; starts_at: string; is_open: boolean; reserved: boolean };
export type Booking = { id: string; property_id: string; title: string | null; slug: string | null; starts_at: string; status: string; stored_status: string; tenant_name: string | null; ended: boolean };
export const visitButton = "inline-flex min-h-11 items-center justify-center rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
export const visitOutline = "inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
export const visitInput = "min-h-11 w-full min-w-0 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm";
export function indiaDate() { return new Date(Date.now()+19800000).toISOString().slice(0,10); }
export function visitTime(value: string, lang: string) {
  return new Intl.DateTimeFormat(lang === "te" ? "te-IN" : "en-IN", { timeZone:"Asia/Kolkata", weekday:"short", day:"numeric", month:"short", year:"numeric", hour:"numeric", minute:"2-digit" }).format(new Date(value)) + " IST";
}

export function AvailabilityLabel({ property }: { property: PropertySummary }) {
  const { lang } = useAppContext();
  const tr = (en:string,te:string) => lang==="te"?te:en;
  const future = property.available_from && property.available_from > indiaDate();
  const date = future ? new Intl.DateTimeFormat(lang==="te"?"te-IN":"en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"}).format(new Date(property.available_from!)) : "";
  const label = property.rental_status==="rented" ? tr("Rented","అద్దెకు ఇచ్చారు") :
    property.rental_status==="temporarily_unavailable" || !property.is_active ? tr("Unavailable","అందుబాటులో లేదు") :
    (property.availability_expires_at && Date.parse(property.availability_expires_at)<=Date.now()) || (property.plan_expires_at && Date.parse(property.plan_expires_at)<=Date.now()) ? tr("Confirmation expired","నిర్ధారణ గడువు ముగిసింది") :
    future ? tr("Move-in from ","అందుబాటులోకి వచ్చే తేదీ: ")+date :
    property.availability_confirmed_at ? tr("Owner confirmed availability","యజమాని అందుబాటును నిర్ధారించారు") : tr("Ask owner about availability","అందుబాటు గురించి యజమానిని అడగండి");
  return <span className="inline-block break-words rounded-lg bg-emerald-50 px-2 py-1 text-xs font-semibold text-emerald-900">{label}</span>;
}

export function RentalAvailabilityControl({ property, onUpdated }: { property: PropertySummary; onUpdated: () => void }) {
  const { lang } = useAppContext();
  const tr = (en:string,te:string) => lang==="te"?te:en;
  const [status,setStatus] = useState(property.rental_status || "available");
  const [date,setDate] = useState(property.available_from && property.available_from >= indiaDate() ? property.available_from : "");
  const [renew,setRenew] = useState(false);
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState("");
  const expiredPaid = property.plan_tier !== "Free" && !!property.plan_expires_at && Date.parse(property.plan_expires_at)<=Date.now();
  return <details className="mt-3 rounded-xl border border-emerald-100 bg-emerald-50/30 p-3">
    <summary className="cursor-pointer font-semibold text-emerald-900">{tr("Update rental availability","అద్దె అందుబాటు మార్చండి")}</summary>
    <form className="mt-3 space-y-3" onSubmit={async e=>{
      e.preventDefault(); setBusy(true);setMessage("");
      try { await clientApiFetch("/api/v1/properties/"+property.id+"/rental-availability",{method:"PATCH",body:JSON.stringify({status,available_from:status==="available"?date||null:null,renew_free:renew})});setMessage(tr("Availability updated.","అందుబాటు మార్చబడింది."));onUpdated(); }
      catch(err){setMessage(err instanceof Error?err.message:tr("Update failed.","మార్పు విఫలమైంది."));} finally {setBusy(false);}
    }}>
      <label className="block space-y-1 text-sm font-semibold">{tr("Rental status","అద్దె స్థితి")}<select className={visitInput} value={status} onChange={e=>setStatus(e.target.value as typeof status)}><option value="available">{tr("Available","అందుబాటులో ఉంది")}</option><option value="rented">{tr("Rented","అద్దెకు ఇచ్చారు")}</option><option value="temporarily_unavailable">{tr("Temporarily unavailable","తాత్కాలికంగా అందుబాటులో లేదు")}</option></select></label>
      {status==="available"? <><label className="block space-y-1 text-sm font-semibold">{tr("Move-in date (optional)","అద్దెకు వచ్చే తేదీ (ఐచ్ఛికం)")}<input className={visitInput} type="date" min={indiaDate()} value={date} onChange={e=>setDate(e.target.value)}/></label>
      {expiredPaid&&<label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={renew} onChange={e=>setRenew(e.target.checked)}/>{tr("Renew expired paid listing as Free","గడువు ముగిసిన ప్లాన్‌ను ఉచితంగా పునరుద్ధరించండి")}</label>}</>:<p className="text-sm text-amber-900">{tr("This hides the listing and cancels upcoming visits.","ఇది ప్రకటనను దాచుతుంది మరియు రాబోయే సందర్శనలను రద్దు చేస్తుంది.")}</p>}
      <button className={visitButton} disabled={busy}>{busy?tr("Saving…","సేవ్ అవుతోంది…"):tr("Save availability","అందుబాటు సేవ్ చేయండి")}</button>
      {message&&<p role="status" className="break-words text-sm">{message}</p>}
    </form>
  </details>;
}

export function VisitSchedulingCard({ property }: { property: PropertySummary }) {
  const { lang } = useAppContext(); const { user,loading } = useAuth();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  const [slots,setSlots]=useState<Slot[]|null>(null);
  const [failed,setFailed]=useState(false);
  const [selected,setSelected]=useState("");
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [requested,setRequested]=useState(false);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    const c=new AbortController();
    clientApiFetch<Slot[]>("/api/v1/property-visits/properties/"+property.id+"/slots",{cache:"no-store",signal:c.signal})
      .then(s=>{if(!c.signal.aborted){setSlots(Array.isArray(s)?s:[]);setFailed(false);}})
      .catch(()=>{if(!c.signal.aborted)setFailed(true);});
    return ()=>c.abort();
  },[property.id,revision]);
  return <section id="visit-scheduling" className="scroll-mt-24 rounded-3xl border bg-white p-4 sm:p-6 space-y-3">
    <h2 className="flex items-center gap-2 text-lg font-extrabold text-emerald-950"><CalendarDays className="h-5 w-5" aria-hidden="true"/>{tr("Schedule a property visit","ఆస్తిని చూడటానికి సమయం ఎంచుకోండి")}</h2>
    <p className="text-sm text-slate-600">{tr("Choose an owner-offered 30-minute viewing time. The owner must confirm your request.","యజమాని ఇచ్చిన 30 నిమిషాల సమయాన్ని ఎంచుకోండి. యజమాని నిర్ధారించాలి.")}</p>
    {failed?<div role="alert" className="text-sm">{tr("Visit times could not load.","సమయాలు లోడ్ కాలేదు.")} <button className={visitOutline} onClick={()=>setRevision(n=>n+1)}>{tr("Retry","మళ్లీ ప్రయత్నించండి")}</button></div>:slots===null?<p role="status">{tr("Loading visit times…","సమయాలు లోడ్ అవుతున్నాయి…")}</p>:slots.length===0?<p className="text-sm text-slate-600">{tr("No times currently offered. Contact the owner for availability.","ప్రస్తుతం సమయాలు లేవు. యజమానిని సంప్రదించండి.")}</p>:<>
      <div className="grid gap-2 sm:grid-cols-2">{slots.map(s=><button type="button" key={s.id} disabled={busy||user?.role==="landlord"||user?.role==="admin"||user?.role==="field_agent"} aria-pressed={selected===s.id} className={visitOutline+(selected===s.id?" border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700":"")} onClick={()=>{setSelected(s.id);setMessage("");setRequested(false);}}>{visitTime(s.starts_at,lang)}</button>)}</div>
      {!loading&&!user&&<Link className={visitButton} href={"/login?next="+encodeURIComponent("/properties/"+property.slug+"#visit-scheduling")}>{tr("Sign in to request a visit","సందర్శన కోసం లాగిన్ చేయండి")}</Link>}
      {user?.role==="tenant"&&<><p className="text-xs text-slate-600">{tr("Your display name is shared with the listing owner. Coordinate the meeting using the owner’s contact details.","మీ పేరు యజమానికి కనిపిస్తుంది. యజమానిని సంప్రదించి సందర్శన వివరాలు తెలుసుకోండి.")}</p><button className={visitButton} disabled={!selected||busy} onClick={async()=>{
        setBusy(true);setMessage("");setRequested(false);
        try {await clientApiFetch("/api/v1/property-visits/bookings",{method:"POST",body:JSON.stringify({slot_id:selected})});setMessage(tr("Request sent. Wait for owner confirmation.","అభ్యర్థన పంపబడింది. యజమాని నిర్ధారణ కోసం వేచి ఉండండి."));setRequested(true);}
        catch(err){setMessage(err instanceof Error?err.message:tr("Request failed.","అభ్యర్థన విఫలమైంది."));}finally{setBusy(false);setSelected("");setRevision(n=>n+1);}
      }}>{busy?tr("Requesting…","పంపుతోంది…"):tr("Request visit","సందర్శన కోరండి")}</button></>}
    </>}
    {message&&<p role="status" className="break-words text-sm font-semibold">{message}</p>}
    {requested&&<Link className={visitOutline} href="/visits">{tr("My visits","నా సందర్శనలు")}</Link>}
    {user?.role==="landlord"&&user.id===property.owner_id&&<Link className={visitButton} href="/visits">{tr("Manage visit times","సందర్శన సమయాలు నిర్వహించండి")}</Link>}
  </section>;
}
