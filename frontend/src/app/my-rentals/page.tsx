"use client";

import Link from "next/link";
import {useEffect,useState} from "react";
import {ArrowRight,Bell,CalendarDays,ClipboardList,Heart,Mail,MapPin,Search,RefreshCw} from "lucide-react";
import {useAuth} from "@/components/AuthProvider";
import {useAppContext} from "@/components/LanguageProvider";
import {RentalOperationsOverview} from "@/components/RentalOperationsOverview";
import {RecentlyViewed} from "@/components/RecentlyViewed";
import {clientApiFetch} from "@/lib/api";
import { visitButton, visitOutline, visitTime } from "@/lib/visit-ui";

type Overview={saved_count:number;open_requirements:number;vacancy_subscriptions:number;future_visits:number;unread_notifications:number;listing_alerts_enabled:boolean;digest_enabled:boolean;digest_cadence:"daily"|"weekly"|null;next_digest_at:string|null};
export default function TenantWorkspace(){
  const {user,loading}=useAuth();const {lang}=useAppContext();
  const t=(a:string,b:string)=>lang==="te"?b:a;
  const id=user?.role==="tenant"?user.id:null;
  const [snapshot,setSnapshot]=useState<{id:string;data:Overview|null;failed:boolean}|null>(null),[revision,setRevision]=useState(0);
  useEffect(()=>{
    if(!id)return;
    const controller=new AbortController();
    setSnapshot(null);
    clientApiFetch<Overview>("/api/v1/automation/tenant-overview",{signal:controller.signal,cache:"no-store"})
      .then(data=>{if(!controller.signal.aborted)setSnapshot({id,data,failed:false});})
      .catch(()=>{if(!controller.signal.aborted)setSnapshot({id,data:null,failed:true});});
    return()=>controller.abort();
  },[id,revision]);
  if(loading)return <p role="status">{t("Loading your rentals…","మీ అద్దె వివరాలు లోడ్ అవుతున్నాయి…")}</p>;
  if(!user)return <section className="mx-auto max-w-lg rounded-2xl border bg-white p-6 text-center space-y-3"><h1 className="text-xl font-bold">{t("My rentals","నా అద్దె ఆస్తులు")}</h1><p>{t("Sign in to see your saved properties and rental activity.","మీ అద్దె వివరాలు చూడడానికి లాగిన్ చేయండి.")}</p><Link href="/login?next=%2Fmy-rentals" className={visitButton}>{t("Sign in","లాగిన్")}</Link></section>;
  if(!id)return <section className="rounded-2xl border bg-white p-5"><p>{t("This workspace is for tenant accounts.","ఈ విభాగం అద్దెదారుల కోసం మాత్రమే.")}</p><Link href="/" className="underline">{t("Browse rentals","అద్దె ఆస్తులు చూడండి")}</Link></section>;
  const data=snapshot?.id===id?snapshot.data:null,failed=snapshot?.id===id&&snapshot.failed;
  const cards=[
    {icon:Heart,title:t("Saved properties","సేవ్ చేసిన ఆస్తులు"),description:t("Review your shortlist and compare properties.","మీ జాబితాను పరిశీలించి ఆస్తులను పోల్చండి."),value:data?.saved_count,href:"/saved"},
    {icon:ClipboardList,title:t("Rental requirements","అద్దె అవసరాలు"),description:t("Manage your requests and offers from owners.","మీ అవసరాలు, యజమానుల ఆఫర్లు నిర్వహించండి."),value:data?.open_requirements,href:"/requirements"},
    {icon:CalendarDays,title:t("Upcoming visits","రాబోయే సందర్శనలు"),description:t("Review requested and confirmed visits.","అభ్యర్థించిన, నిర్ధారించిన సందర్శనలు చూడండి."),value:data?.future_visits,href:"/visits"},
    {icon:Bell,title:t("Vacancy alerts","ఖాళీ ఆస్తుల అలర్ట్లు"),description:t("Manage followed properties and new-listing alerts.","ఖాళీ ఆస్తులు, కొత్త ప్రకటనల అలర్ట్లు నిర్వహించండి."),value:data?.vacancy_subscriptions,href:"/notifications"},
    {icon:MapPin,title:t("Plan a visit route","సందర్శన మార్గం"),description:t("Arrange your shortlist and confirmed appointments.","మీ జాబితా, నిర్ధారించిన సందర్శనలను క్రమపరచండి."),href:"/visit-plan"},
    {icon:Mail,title:t("Rental digest","అద్దె సంక్షిప్త సమాచారం"),description:data?.digest_enabled?(data.digest_cadence==="weekly"?t("Weekly digest enabled","వారపు సమాచారం ప్రారంభం"):t("Daily digest enabled","రోజువారీ సమాచారం ప్రారంభం")):t("Choose matching rentals and delivery preferences.","సరిపోయే ఆస్తులు, సమాచార ప్రాధాన్యతలు ఎంచుకోండి."),href:"/digest"},
  ];
  return <section className="space-y-5">
    <header className="rounded-2xl bg-brand-900 p-5 text-white sm:p-6">
      <h1 className="text-2xl font-extrabold sm:text-3xl">{t("My rentals","నా అద్దె ఆస్తులు")}</h1>
      <p className="mt-2 break-words text-emerald-100">{t("Find, shortlist and visit your next home in Rayachoti.","రాయచోటిలో మీ తదుపరి ఇంటిని వెతకండి, సేవ్ చేసి సందర్శించండి.")}</p>
      <div className="mt-4 flex flex-wrap gap-2"><Link href="/" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 py-2 font-bold text-emerald-900"><Search size={18} aria-hidden="true"/>{t("Browse rentals","అద్దె ఆస్తులు చూడండి")}</Link><Link href="/discover" className="inline-flex min-h-11 items-center rounded-xl border border-emerald-200 px-4 py-2 font-semibold">{t("Smart search","స్మార్ట్ శోధన")}</Link></div>
    </header>
    <div className="flex flex-wrap justify-between items-center gap-2"><h2 className="text-lg font-bold">{t("Your rental activity","మీ అద్దె కార్యకలాపాలు")}</h2><button type="button" onClick={()=>setRevision(r=>r+1)} className={visitOutline}><RefreshCw size={16} aria-hidden="true" className="mr-2"/>{t("Refresh","రిఫ్రెష్")}</button></div>
    {failed?<p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm">{t("Activity totals could not load. Your rental tools are still available.","కార్యకలాపాల లెక్కలు లోడ్ కాలేదు. మీ సాధనాలు అందుబాటులో ఉన్నాయి.")}</p>:!data?<p role="status" className="text-sm text-slate-600">{t("Loading activity…","కార్యకలాపాలు లోడ్ అవుతున్నాయి…")}</p>:<div className="flex flex-wrap gap-3 text-sm"><Link href="/notifications" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 font-semibold text-emerald-900">{data.unread_notifications} {t("unread updates","చదవని అలర్ట్లు")}</Link><span className="rounded-xl bg-white border px-3 py-2">{t("New listing alerts","కొత్త ప్రకటనల అలర్ట్లు")}: {data.listing_alerts_enabled?t("On","ఆన్"):t("Off","ఆఫ్")}</span>{data.digest_enabled&&data.next_digest_at&&<span className="rounded-xl bg-white border px-3 py-2">{t("Next digest","తదుపరి సమాచారం")}: {visitTime(data.next_digest_at,lang)}</span>}</div>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{cards.map(({icon:Icon,title,description,value,href})=><Link key={href} href={href} className="group min-w-0 flex flex-col gap-3 rounded-2xl border bg-white p-4 shadow-sm hover:border-emerald-500 focus-visible:ring-2 focus-visible:ring-emerald-700">
      <div className="flex items-center justify-between gap-2"><span className="rounded-xl bg-emerald-50 p-3 text-emerald-700"><Icon size={23} aria-hidden="true"/></span>{value!==undefined&&<strong className="text-2xl tabular-nums text-emerald-900">{value}</strong>}</div><h3 className="text-base font-bold">{title}</h3><p className="text-sm text-slate-600 flex-1">{description}</p><span className="flex items-center gap-2 text-sm font-semibold text-emerald-800">{t("Open","తెరవండి")} <ArrowRight size={16} aria-hidden="true"/></span></Link>)}</div>
    <RentalOperationsOverview/>
    <RecentlyViewed key={id}/>
  </section>;
}

