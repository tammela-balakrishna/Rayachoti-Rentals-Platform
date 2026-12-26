"use client";
import Link from "next/link";
import {useEffect,useState} from "react";
import {MessagesSquare,ClipboardList,House,Wallet,Wrench,ArrowUpRight} from "lucide-react";
import {useAppContext} from "./LanguageProvider";
import {clientApiFetch} from "@/lib/api";

type Overview={open_enquiries?:number;active_tenancies:number;pending_tenancies:number;unread_messages:number;open_maintenance:number;outstanding_invoices:number};
export function RentalOperationsOverview({onTabChange,refreshKey=0}:{onTabChange?:(tab:"leads"|"messages"|"tenancies"|"rent"|"maintenance")=>void;refreshKey?:number}={}){
 const {user,lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const id=user&&["tenant","landlord","admin"].includes(user.role)?user.id:null;
 const [snapshot,setSnapshot]=useState<{id:string;data:Overview|null;error:boolean}|null>(null);
 useEffect(()=>{if(!id)return;const c=new AbortController();const load=()=>clientApiFetch<Overview>("/api/v1/rental-operations/overview",{signal:c.signal}).then(data=>{if(!c.signal.aborted)setSnapshot({id,data,error:false})}).catch(()=>{if(!c.signal.aborted)setSnapshot({id,data:null,error:true})});void load();window.addEventListener("focus",load);return()=>{c.abort();window.removeEventListener("focus",load)}},[id,refreshKey]);
 if(!id)return null;
 const data=snapshot?.id===id?snapshot.data:null,error=snapshot?.id===id&&snapshot.error;
 const cards=[
  ...((user?.role==="landlord"||user?.role==="admin")?[{icon:ClipboardList,label:t("Open enquiries","తెరిచిన విచారణలు"),value:data?.open_enquiries,tab:"leads"}]:[]),
  {icon:House,label:t("Active tenancies","క్రియాశీల అద్దె ఒప్పందాలు"),value:data?.active_tenancies,tab:"tenancies"},
  {icon:MessagesSquare,label:t("Unread messages","చదవని సందేశాలు"),value:data?.unread_messages,tab:"messages"},
  {icon:Wallet,label:t("Outstanding rent records","చెల్లించాల్సిన అద్దె రికార్డులు"),value:data?.outstanding_invoices,tab:"rent"},
  {icon:Wrench,label:t("Open maintenance","పెండింగ్ నిర్వహణ పనులు"),value:data?.open_maintenance,tab:"maintenance"}
 ];
 return <section className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-bold">{t("Rental management","అద్దె నిర్వహణ")}</h2><Link href="/rental-workspace" className="rr-button rr-outline">{t("Open workspace","నిర్వహణ విభాగం తెరవండి")} <ArrowUpRight size={16}/></Link></div>
 {error&&<p role="status" className="text-sm text-amber-800">{t("Counts are unavailable. Your management tools are still accessible.","లెక్కలు అందుబాటులో లేవు. నిర్వహణ సాధనాలను ఇంకా తెరవవచ్చు.")}</p>}
 {data&&data.pending_tenancies>0&&<Link href="/rental-workspace?tab=tenancies" onClick={e=>{if(onTabChange&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey){e.preventDefault();onTabChange("tenancies")}}} className="block rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm font-semibold">{data.pending_tenancies} {t("pending tenancy proposals","పెండింగ్ అద్దె ప్రతిపాదనలు")}</Link>}
 <div className="grid grid-cols-2 gap-2 lg:grid-cols-3">{cards.map(({icon:Icon,label,value,tab})=><Link key={tab} href={"/rental-workspace?tab="+tab} onClick={e=>{if(onTabChange&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey){e.preventDefault();onTabChange(tab as "leads"|"messages"|"tenancies"|"rent"|"maintenance")}}} className="rr-surface min-w-0 p-3 space-y-2 hover:border-emerald-500"><Icon className="text-brand-700" size={21}/><strong className="block text-xl tabular-nums">{value??"—"}</strong><span className="block text-sm break-words text-slate-700">{label}</span></Link>)}</div></section>
}
