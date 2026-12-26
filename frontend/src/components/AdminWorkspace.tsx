"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState,type ReactNode } from "react";
import { Activity, Building2, ChevronLeft, ChevronRight, ClipboardList, Menu, ShieldCheck, Users, X, ChartNoAxesCombined, MessageSquare } from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { ResponsiveDialog } from "./ResponsiveDialog";
export function AdminWorkspace({children}:{children:ReactNode}){
 const {user,lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const path=usePathname();const [collapsed,setCollapsed]=useState(false),[drawer,setDrawer]=useState(false);
 if(!user||!["admin","field_agent"].includes(user.role))return <>{children}</>;
 const links=user.role==="admin"?[
 {href:"/admin",label:t("Users & operations","వినియోగదారులు"),icon:Users},
 {href:"/admin/properties",label:t("External properties","ఇతర వేదికల ఆస్తులు"),icon:Building2},
 {href:"/admin/verifications",label:t("Field verifications","ఫీల్డ్ తనిఖీలు"),icon:ShieldCheck},
 {href:"/admin/operations",label:t("System health & audit","సిస్టమ్ స్థితి, ఆడిట్"),icon:Activity},
 {href:"/admin/grievances",label:t("Grievances","ఫిర్యాదులు"),icon:MessageSquare},
 {href:"/market-intelligence",label:t("Market intelligence","మార్కెట్ విశ్లేషణ"),icon:ChartNoAxesCombined},
 {href:"/rental-workspace",label:t("Listing reports & reviews","ఆస్తి నివేదికలు మరియు సమీక్షలు"),icon:ClipboardList},
 {href:"/reports",label:t("Community reports","సమాజ నివేదికలు"),icon:ClipboardList},
 {href:"/dashboard",label:t("Property tools","ఆస్తి నిర్వహణ"),icon:Building2},
 ]:[{href:"/admin/verifications",label:t("Assigned verifications","కేటాయించిన తనిఖీలు"),icon:ShieldCheck},{href:"/reports",label:t("Community reports","సమాజ నివేదికలు"),icon:ClipboardList}];
 const nav=(compact:boolean)=><nav aria-label={t("Staff navigation","సిబ్బంది నావిగేషన్")} className="space-y-1">{links.map(({href,label,icon:Icon})=><Link key={href} href={href} onClick={()=>setDrawer(false)} aria-current={path===href?"page":undefined} aria-label={label} title={compact?label:undefined} className={"flex min-h-12 min-w-0 items-center gap-3 rounded-lg p-3 text-sm font-semibold "+(path===href?"bg-brand-50 text-brand-900":"text-slate-700 hover:bg-slate-50")}><Icon size={20} className="shrink-0" aria-hidden="true"/>{!compact&&<span className="break-words">{label}</span>}</Link>)}</nav>;
 return <div className="min-w-0"><button className="rr-button rr-outline mb-3 xl:hidden" aria-label={t("Open staff menu","సిబ్బంది మెనూ తెరవండి")} aria-expanded={drawer} onClick={()=>setDrawer(true)}><Menu size={18}/>{t("Staff menu","సిబ్బంది మెనూ")}</button>
 {drawer&&<ResponsiveDialog title={t("Staff menu","సిబ్బంది మెనూ")} onClose={()=>setDrawer(false)}><div className="p-4"><div className="flex justify-between items-center mb-3"><h2 className="font-bold">{t("Staff menu","సిబ్బంది మెనూ")}</h2><button className="rr-button rr-outline" aria-label={t("Close staff menu","మెనూ మూసివేయండి")} onClick={()=>setDrawer(false)}><X size={18}/></button></div>{nav(false)}</div></ResponsiveDialog>}
 <div className="flex min-w-0 gap-4"><aside className={"hidden xl:block rr-surface self-start sticky top-24 shrink-0 p-2 "+(collapsed?"w-20":"w-56")}><button type="button" className="rr-button rr-outline mb-2 w-full" onClick={()=>setCollapsed(v=>!v)} aria-label={collapsed?t("Expand staff sidebar","సైడ్‌బార్ విస్తరించండి"):t("Collapse staff sidebar","సైడ్‌బార్ చిన్నది చేయండి")} aria-expanded={!collapsed}>{collapsed?<ChevronRight size={18}/>:<><ChevronLeft size={18}/>{t("Collapse","చిన్నది")}</>}</button>{nav(collapsed)}</aside><div className="min-w-0 flex-1">{children}</div></div></div>;
}

