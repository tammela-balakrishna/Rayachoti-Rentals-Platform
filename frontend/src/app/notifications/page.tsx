"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Bell, BellOff } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import { pushConfigured, currentPushDevice, enablePush, disablePush, clearPushForLogout } from "@/lib/push";
import { BHK_OPTIONS, RAYACHOTI_NEIGHBORHOODS, rentalTypeLabel } from "@/lib/rayachoti";
import { visitButton, visitOutline, visitInput } from "@/lib/visit-ui";

type Notice={id:string;kind:string;path:string;created_at:string;read_at:string|null};
type Inbox={items:Notice[];unread:number;has_more:boolean};
type Pref={enabled:boolean;neighborhood_slug:string|null;bhk_type:string|null;max_rent:number|null};
const ROOT="/api/v1/notifications";
const EMPTY:Pref={enabled:false,neighborhood_slug:null,bhk_type:null,max_rent:null};
const texts:Record<string,[string,string]>={
  rental_digest:["Your rental digest is ready","మీ అద్దె ఆస్తుల సారాంశం సిద్ధం"],
  availability_reminder:["Confirm your rental availability","మీ అద్దె అందుబాటును నిర్ధారించండి"],
  property_available:["A property you are interested in is available now","మీకు ఆసక్తి ఉన్న ఆస్తి ఇప్పుడు అందుబాటులో ఉంది"],
  new_listing:["New rental matches your alert","మీ అలర్ట్‌కు సరిపోయే కొత్త అద్దె ఆస్తి"],
  rental_request:["A tenant is looking for a rental matching your listing","మీ ఆస్తికి సరిపోయే అద్దె అవసరం వచ్చింది"],
  lead_followup:["Enquiry follow-up due","విచారణ ఫాలో-అప్ సమయం"],
  rent_due:["Rent record due","అద్దె చెల్లింపు గడువు"],
  rental_message:["New rental message","కొత్త అద్దె సందేశం"],
  rental_offer_response:["Rental offer response","అద్దె ఆఫర్ స్పందన"],
  tenancy_proposed:["New tenancy proposal","కొత్త అద్దె ప్రతిపాదన"],
  tenancy_updated:["Tenancy updated","అద్దె నవీకరించబడింది"],
  rent_auto_updated:["Automatic rent invoice settings changed","ఆటోమేటిక్ అద్దె బిల్లు సెట్టింగ్‌లు మారాయి"],
  rent_invoice:["New rent record","కొత్త అద్దె రికార్డు"],
  rent_payment_recorded:["Rent payment awaiting confirmation","అద్దె చెల్లింపు నిర్ధారణ వేచి ఉంది"],
  maintenance_request:["New maintenance request","కొత్త నిర్వహణ అభ్యర్థన"],
  maintenance_updated:["Maintenance request updated","నిర్వహణ నవీకరించబడింది"],
  rental_offer:["An owner sent an offer for your rental request","మీ అద్దె అభ్యర్థనకు యజమాని ఆఫర్ పంపారు"],
  visit_requested:["New property visit request","కొత్త సందర్శన అభ్యర్థన"],
  visit_confirmed:["Visit confirmed","సందర్శన నిర్ధారించబడింది"],
  visit_rejected:["Visit declined","సందర్శన తిరస్కరించబడింది"],
  visit_cancelled:["Visit cancelled","సందర్శన రద్దయింది"],
  visit_completed:["Visit completed","సందర్శన పూర్తయింది"],
  visit_no_show:["Visit attendance updated","సందర్శన హాజరు మార్చబడింది"]
};
function validPath(p:string){return ["/requirements","/visits","/dashboard","/digest"].includes(p)||/^\/properties\/[a-zA-Z0-9-]+$/.test(p)?p:"/notifications";}
export default function NotificationsPage(){
  const {user,loading}=useAuth();const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  if(loading)return <p role="status">{tr("Loading…","లోడ్ అవుతోంది…")}</p>;
  if(!user)return <section className="mx-auto max-w-lg space-y-4 rounded-3xl border bg-white p-6 text-center"><Bell className="mx-auto h-9 w-9 text-emerald-700"/><h1 className="text-2xl font-bold">{tr("Notifications","నోటిఫికేషన్లు")}</h1><Link className={visitButton} href="/login?next=%2Fnotifications">{tr("Sign in","లాగిన్ చేయండి")}</Link></section>;
  if(!["tenant","landlord","admin"].includes(user.role))return <p>{tr("Notifications are for tenant and landlord accounts.","అద్దెదారులు మరియు యజమానుల కోసం నోటిఫికేషన్లు.")}</p>;
  return <InboxView key={user.id} tenant={user.role==="tenant"}/>;
}
function InboxView({tenant}:{tenant:boolean}){
  const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  const [inbox,setInbox]=useState<Inbox|null>(null);const [pref,setPref]=useState<Pref>(EMPTY);const [prefReady,setPrefReady]=useState(false);
  const [interests,setInterests]=useState<{id:string;title:string|null}[]|null>(null);
  const [budget,setBudget]=useState("");const [offset,setOffset]=useState(0);
  const [push,setPush]=useState(false);const [pushServer,setPushServer]=useState(false);
  const [busy,setBusy]=useState(false);const [error,setError]=useState("");const [message,setMessage]=useState("");
  const refresh=useCallback(async(signal?:AbortSignal)=>{
    try{const data=await clientApiFetch<Inbox>(ROOT+"?offset="+offset,{signal,cache:"no-store"});if(!signal?.aborted)setInbox(data);}
    catch(e){if(!signal?.aborted)setError(e instanceof Error?e.message:"Could not load notifications.");}
  },[offset]);
  useEffect(()=>{const c=new AbortController();void refresh(c.signal);return()=>c.abort();},[refresh]);
  useEffect(()=>{
    const c=new AbortController();setPush(!!currentPushDevice());
    if(tenant)clientApiFetch<{id:string;title:string|null}[]>("/api/v1/properties/me/interests",{signal:c.signal,cache:"no-store"}).then(setInterests).catch(()=>{if(!c.signal.aborted)setError("Could not load property alerts.");});
    if(tenant)clientApiFetch<Pref>(ROOT+"/preferences",{signal:c.signal,cache:"no-store"}).then(p=>{if(!c.signal.aborted){setPref(p);setBudget(p.max_rent?String(p.max_rent):"");setPrefReady(true);}}).catch(()=>{if(!c.signal.aborted)setError("Could not load alert preferences.");});
    clientApiFetch<{configured:boolean}>(ROOT+"/push-status",{signal:c.signal,cache:"no-store"}).then(p=>{if(!c.signal.aborted)setPushServer(p.configured===true);}).catch(()=>{});
    return()=>c.abort();
  },[tenant]);
  useEffect(()=>{const event=()=>void refresh();window.addEventListener("rr-notification",event);return()=>window.removeEventListener("rr-notification",event);},[refresh]);
  const perform=async(fn:()=>Promise<unknown>,msg:string)=>{setBusy(true);setError("");setMessage("");try{await fn();setMessage(msg);window.dispatchEvent(new Event("rr-notification"));await refresh();}catch(e){setError(e instanceof Error?e.message:tr("Action failed.","చర్య విఫలమైంది."));}finally{setBusy(false);}};
  return <section className="space-y-5">
    <header className="flex flex-wrap justify-between gap-3"><div><h1 className="text-2xl font-extrabold text-emerald-950 sm:text-3xl">{tr("Notifications","నోటిఫికేషన్లు")}</h1><p className="text-sm text-slate-600">{inbox?.unread??0} {tr("unread updates","చదవని నోటిఫికేషన్లు")}</p></div><button className={visitOutline} onClick={()=>void refresh()}>{tr("Refresh","రిఫ్రెష్")}</button></header>
    {error&&<p role="alert" className="break-words rounded-xl bg-red-50 p-3 text-sm text-red-900">{error}</p>}{message&&<p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm">{message}</p>}
    {tenant&&<Link href="/digest" className={visitButton}>{tr("Daily / weekly rental digest","రోజువారీ / వారపు అద్దె సారాంశం")}</Link>}
    <div className="grid gap-4 lg:grid-cols-2">
    {tenant&&<form className="space-y-3 rounded-2xl border bg-white p-4 sm:p-6" onSubmit={e=>{e.preventDefault();void perform(()=>clientApiFetch(ROOT+"/preferences",{method:"PUT",body:JSON.stringify({...pref,max_rent:budget?Number(budget):null})}),tr("Alert preferences saved.","అలర్ట్ ఎంపికలు సేవ్ అయ్యాయి."));}}>
      <h2 className="text-lg font-bold">{tr("New listing alerts","కొత్త ఆస్తుల అలర్ట్లు")}</h2>
      <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" checked={pref.enabled} onChange={e=>setPref({...pref,enabled:e.target.checked})}/>{tr("Notify me about matching new rentals","సరిపోయే కొత్త అద్దె ఆస్తుల గురించి తెలియజేయండి")}</label>
      <label className="block text-sm font-semibold">{tr("Locality","ప్రాంతం")}<select aria-label={tr("Locality","ప్రాంతం")} className={visitInput} value={pref.neighborhood_slug||""} onChange={e=>setPref({...pref,neighborhood_slug:e.target.value||null})}><option value="">{tr("Any locality","ఏ ప్రాంతమైనా")}</option>{RAYACHOTI_NEIGHBORHOODS.map(a=><option key={a.slug} value={a.slug}>{lang==="te"?a.nameTe:a.nameEn}</option>)}</select></label>
      <label className="block text-sm font-semibold">{tr("Rental type","అద్దె రకం")}<select aria-label={tr("Rental type","అద్దె రకం")} className={visitInput} value={pref.bhk_type||""} onChange={e=>setPref({...pref,bhk_type:e.target.value||null})}><option value="">{tr("Any type","ఏ రకమైనా")}</option>{BHK_OPTIONS.map(b=><option key={b} value={b}>{rentalTypeLabel(b,lang)}</option>)}</select></label>
      <label className="block text-sm font-semibold">{tr("Maximum monthly rent (₹)","గరిష్ఠ నెల అద్దె (₹)")}<input aria-label={tr("Maximum monthly rent (₹)","గరిష్ఠ నెల అద్దె (₹)")} type="number" min={1} max={500000} step={1} className={visitInput} value={budget} onChange={e=>setBudget(e.target.value)}/></label>
      <button className={visitButton} disabled={!prefReady||busy}>{tr("Save alert","అలర్ట్ సేవ్ చేయండి")}</button>
    </form>}
    <section className="space-y-3 rounded-2xl border bg-white p-4 sm:p-6"><h2 className="flex items-center gap-2 text-lg font-bold">{push?<Bell className="h-5 w-5"/>:<BellOff className="h-5 w-5"/>}{tr("Browser notifications","బ్రౌజర్ నోటిఫికేషన్లు")}</h2><p className="text-sm text-slate-600">{tr("Optional device alerts. Your in-app inbox works even when push is disabled.","పరికర అలర్ట్లు ఐచ్ఛికం. పుష్ ఆఫ్ ఉన్నా ఇన్‌బాక్స్ పనిచేస్తుంది.")}</p>
      {!pushConfigured||!pushServer?<p className="text-sm text-slate-600">{tr("Push is not configured yet. In-app notifications remain available.","పుష్ ఇంకా సెటప్ కాలేదు. ఇన్‌బాక్స్ అందుబాటులో ఉంది.")}</p>:<button disabled={busy} className={visitButton} onClick={()=>void perform(async()=>{if(push){await disablePush();setPush(false);}else{await enablePush();setPush(true);}},tr("Browser preference updated.","బ్రౌజర్ ఎంపిక మార్చబడింది."))}>{push?tr("Disable this browser","ఈ బ్రౌజర్‌ను నిలిపివేయండి"):tr("Enable browser notifications","బ్రౌజర్ నోటిఫికేషన్లు ప్రారంభించండి")}</button>}
      <button type="button" className={visitOutline} disabled={busy} onClick={()=>void perform(async()=>{await clientApiFetch(ROOT+"/devices/all",{method:"DELETE"});await clearPushForLogout();setPush(false);},tr("All device registrations removed.","అన్ని పరికరాల రిజిస్ట్రేషన్లు తొలగించబడ్డాయి."))}>{tr("Remove all push devices","అన్ని పుష్ పరికరాలు తొలగించండి")}</button>
    </section></div>
    {tenant&&interests&&interests.length>0&&<section className="space-y-3 rounded-2xl border bg-white p-4"><h2 className="font-bold">{tr("Upcoming property alerts","రాబోయే ఆస్తుల అలర్ట్లు")}</h2>{interests.map(p=><div key={p.id} className="flex flex-wrap items-center justify-between gap-2 border-t pt-2">{p.title?<Link className="font-semibold underline" href={"/properties/"+p.id}>{p.title}</Link>:<p>{tr("Listing currently unavailable","ఆస్తి ప్రస్తుతం అందుబాటులో లేదు")}</p>}<button disabled={busy} className={visitOutline} onClick={()=>void perform(async()=>{await clientApiFetch("/api/v1/properties/"+p.id+"/interest",{method:"DELETE"});setInterests(old=>old?.filter(x=>x.id!==p.id)??null);},tr("Alert removed.","అలర్ట్ తొలగించబడింది."))}>{tr("Remove alert","అలర్ట్ తొలగించండి")}</button></div>)}</section>}
    <div className="flex flex-wrap justify-between gap-2"><h2 className="text-lg font-bold">{tr("Your updates","మీ అప్‌డేట్లు")}</h2><button className={visitOutline} disabled={busy||!inbox?.unread} onClick={()=>void perform(()=>clientApiFetch(ROOT+"/read-all",{method:"POST"}),tr("All marked as read.","అన్నీ చదివినట్లు గుర్తించబడ్డాయి."))}>{tr("Mark all read","అన్నీ చదివినవి")}</button></div>
    {!inbox?<p role="status">{tr("Loading updates…","అప్‌డేట్లు లోడ్ అవుతున్నాయి…")}</p>:inbox.items.length===0?<p className="rounded-2xl border bg-white p-5">{tr("No updates yet.","ఇంకా అప్‌డేట్లు లేవు.")}</p>:<div className="space-y-2">{inbox.items.map(n=><article key={n.id} className={"flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4 "+(n.read_at?"bg-white":"border-emerald-200 bg-emerald-50")}><div className="min-w-0"><h3 className="break-words font-semibold">{texts[n.kind]?.[lang==="te"?1:0]||tr("Rental update","అద్దె అప్‌డేట్")}</h3><p className="text-xs text-slate-600">{new Date(n.created_at).toLocaleString(lang==="te"?"te-IN":"en-IN",{timeZone:"Asia/Kolkata"})}</p></div><div className="flex flex-wrap gap-2">{!n.read_at&&<button className={visitOutline} disabled={busy} onClick={()=>void perform(()=>clientApiFetch(ROOT+"/"+n.id+"/read",{method:"POST"}),tr("Marked as read.","చదివినట్లు గుర్తించబడింది."))}>{tr("Mark read","చదివినది")}</button>}<Link className={visitButton} href={validPath(n.path)}>{tr("View","చూడండి")}</Link></div></article>)}</div>}
    <div className="flex gap-2">{offset>0&&<button className={visitOutline} onClick={()=>setOffset(n=>n-20)}>{tr("Previous","మునుపటి")}</button>}{inbox?.has_more&&<button className={visitOutline} onClick={()=>setOffset(n=>n+20)}>{tr("Next","తదుపరి")}</button>}</div>
  </section>;
}

