"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Bell, Building2, CalendarDays, ChevronDown, ClipboardList, Heart, Home, LogOut, Menu, Search, UserRound, X } from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { useDiscovery } from "./PropertyDiscoveryProvider";
import { clientApiFetch } from "@/lib/api";
import { BrandMark } from "./BrandMark";
import { PwaInstall } from "./PwaInstall";

type Destination = { href: string; label: string };

export function Header() {
  const pathname = usePathname();
  const {lang,setLang,t,user,logout} = useAppContext();
  const tr = (en:string,te:string) => lang==="te"?te:en;
  const {comparisonIds,savedIds} = useDiscovery();
  const [menuOpen,setMenuOpen] = useState(false), [moreOpen,setMoreOpen] = useState(false), [logoutError,setLogoutError] = useState(false);
  const menuButton=useRef<HTMLButtonElement>(null), moreButton=useRef<HTMLButtonElement>(null);
  const moreRegion=useRef<HTMLDivElement>(null);
  const close=()=>{setMenuOpen(false);setMoreOpen(false)};
  useEffect(()=>{close()},[pathname]);
  useEffect(()=>{
    function handleKey(e:KeyboardEvent){
      if(e.key!=="Escape")return;
      if(moreOpen){setMoreOpen(false);moreButton.current?.focus();}
      else if(menuOpen){setMenuOpen(false);menuButton.current?.focus();}
    }
    function clickOutside(e:PointerEvent){if(moreOpen&&!moreRegion.current?.contains(e.target as Node))setMoreOpen(false)}
    window.addEventListener("keydown",handleKey);window.addEventListener("pointerdown",clickOutside);
    return()=>{window.removeEventListener("keydown",handleKey);window.removeEventListener("pointerdown",clickOutside)}
  },[menuOpen,moreOpen]);
  const [unread,setUnread]=useState<{id:string;count:number}|null>(null);
  useEffect(()=>{
    if(!user||!["tenant","landlord","admin"].includes(user.role))return;
    const c=new AbortController();
    const load=()=>clientApiFetch<{unread:number}>("/api/v1/notifications/unread-count",{cache:"no-store",signal:c.signal}).then(r=>{
      if(!c.signal.aborted)setUnread({id:user.id,count:typeof r.unread==="number"?r.unread:0});
    }).catch(()=>{});
    void load();window.addEventListener("focus",load);window.addEventListener("rr-notification",load);
    return()=>{c.abort();window.removeEventListener("focus",load);window.removeEventListener("rr-notification",load);};
  },[user?.id,user?.role,pathname]);

  const unreadCount=unread && unread.id===user?.id?unread.count:0;
  const tenant=user?.role==="tenant", landlord=user?.role==="landlord", admin=user?.role==="admin", field=user?.role==="field_agent", guest=!user;
  const active=(href:string)=>href==="/"?pathname==="/":pathname===href || pathname.startsWith(href+"/");
  const labelWithCount=(label:string,count:number)=>count>0?`${label} (${count>99?"99+":count})`:label;
  const primary:Destination[]=[
    {href:"/",label:t("browseHomes")},
    ...(guest||tenant||landlord?[{href:"/requirements",label:landlord?tr("Rental requests","అద్దె అవసరాలు"):tr("I need a rental","అద్దె ఇల్లు కావాలి")}]:[]),
    {href:"/discover",label:tr("Discover","స్మార్ట్ శోధన")},
    ...(guest||landlord||admin?[{href:"/dashboard",label:guest?t("listProperty"):t("dashboard")}]:[]),
    ...(tenant?[{href:"/my-rentals",label:tr("My rentals","నా అద్దె ఆస్తులు")}]:[]),
    ...(admin?[{href:"/admin",label:tr("Admin Console","అడ్మిన్ కన్సోల్")}]:[]),
    ...(field?[{href:"/admin/verifications",label:t("fieldVerify")}]:[]),
  ];
  const secondary:Destination[]=[
    ...(tenant||landlord||admin?[{href:"/rental-workspace",label:tr("Rental workspace","అద్దె నిర్వహణ")}]:[]),
    ...(guest||tenant?[{href:"/saved",label:labelWithCount(tr("Saved","సేవ్ చేసినవి"),savedIds.length)}]:[]),
    {href:"/affordability",label:tr("Rent calculator","అద్దె ఖర్చు అంచనా")},
    {href:"/compare",label:labelWithCount(tr("Compare","పోలిక"),comparisonIds.length)},
    {href:"/assistant",label:tr("Ask AI","అసిస్టెంట్")},
    ...(tenant||landlord||admin?[{href:"/notifications",label:labelWithCount(tr("Alerts","అలర్ట్లు"),unreadCount)},{href:"/visits",label:tr("Visits","సందర్శనలు")}]:[]),
    ...(landlord||admin?[{href:"/dashboard#owner-plans",label:t("ownerPlans")},{href:"/dashboard/payments",label:tr("Payment history","చెల్లింపు చరిత్ర")},{href:"/market-intelligence",label:tr("Market intelligence","మార్కెట్ విశ్లేషణ")}]:[]),
    ...(admin?[{href:"/admin/verifications",label:t("fieldVerify")},{href:"/admin/operations",label:tr("System health","సిస్టమ్ స్థితి")},{href:"/admin/grievances",label:tr("Grievances","ఫిర్యాదులు")},{href:"/account/security",label:tr("Account security","ఖాతా భద్రత")}]:[]),
    {href:"/reports",label:tr("Report vacancy","ఖాళీ ఆస్తి నివేదిక")},
    ...(tenant?[{href:"/digest",label:tr("Rental digest","అద్దె సమాచారం")},{href:"/visit-plan",label:tr("Visit plan","సందర్శన ప్రణాళిక")}]:[])
  ];
  const profile=user ? admin?"/admin":field?"/admin/verifications":landlord?"/dashboard":"/my-rentals" : "/login";
  const showDock=(guest||tenant||landlord)&&!pathname.startsWith("/properties/")&&!pathname.startsWith("/admin");
  const dock=landlord?[
    {href:"/dashboard",label:tr("Overview","సారాంశం"),icon:Home},
    {href:"/dashboard#my-listings",label:tr("Listings","ఆస్తులు"),icon:Building2},
    {href:"/requirements",label:tr("Requests","అవసరాలు"),icon:ClipboardList},
    {href:"/visits",label:tr("Visits","సందర్శనలు"),icon:CalendarDays},
    {href:"/notifications",label:tr("Alerts","అలర్ట్లు"),icon:Bell},
  ]:[
    {href:"/",label:tr("Home","హోమ్"),icon:Home},
    {href:"/discover",label:tr("Search","వెతకండి"),icon:Search},
    {href:"/saved",label:tr("Saved","సేవ్"),icon:Heart},
    {href:tenant?"/visits":"/requirements",label:tenant?tr("Visits","సందర్శనలు"):tr("Need rental","అద్దె కావాలి"),icon:tenant?CalendarDays:ClipboardList},
    {href:profile,label:tr("Profile","ప్రొఫైల్"),icon:UserRound},
  ];
  function navLink(item:Destination) {
    const selected=active(item.href);
    return <Link key={item.href} href={item.href} onClick={close} aria-current={selected?"page":undefined} className={`flex min-h-11 min-w-0 items-center rounded-lg px-3 py-2 text-sm font-semibold ${selected?"bg-brand-50 text-brand-900":"text-slate-700 hover:bg-slate-100"}`}>{item.label}</Link>;
  }

  return <>
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-3 py-2 sm:px-6 xl:gap-4">
        <Link href="/" onClick={close} className="flex min-w-0 flex-1 items-center gap-2 xl:flex-none">
          <BrandMark className="h-10 w-10"/>
          <span className="min-w-0"><span className="block break-words text-sm font-bold leading-tight text-brand-900 sm:text-base">{t("brandName")}</span><span className="block text-[11px] leading-tight text-slate-600">{t("operatedBy")}</span></span>
        </Link>
        <div className="flex shrink-0 items-center gap-1 xl:hidden">
          <button type="button" onClick={()=>setLang(lang==="en"?"te":"en")} aria-label={tr("Switch to Telugu","Switch to English")} className="min-h-11 rounded-lg border border-slate-200 px-2 text-xs font-semibold text-brand-900">{lang==="en"?"తెలుగు":"EN"}</button>
          <button ref={menuButton} type="button" aria-label={menuOpen?"Close menu":"Open menu"} aria-expanded={menuOpen} aria-controls="site-navigation" onClick={()=>setMenuOpen(v=>!v)} className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 text-slate-700">{menuOpen?<X size={21}/>:<Menu size={21}/>}</button>
        </div>
        <div id="site-navigation" className={`${menuOpen?"flex":"hidden"} max-h-[calc(100dvh-5rem)] w-full min-w-0 flex-col gap-2 overflow-y-auto border-t border-slate-100 pt-2 xl:max-h-none xl:w-auto xl:flex xl:flex-1 xl:flex-row xl:items-center xl:justify-end xl:overflow-visible xl:border-0 xl:pt-0`}>
          <nav aria-label="Main navigation" className="flex min-w-0 flex-col gap-1 xl:flex-row xl:items-center">
            {primary.map(navLink)}
            <div ref={moreRegion} className="relative min-w-0">
              <button ref={moreButton} type="button" onClick={()=>setMoreOpen(v=>!v)} aria-expanded={moreOpen} aria-controls="secondary-nav" className="hidden min-h-11 items-center gap-1 rounded-lg px-3 text-sm font-semibold text-slate-700 hover:bg-slate-100 xl:flex">{tr("More","మరిన్ని")}<ChevronDown aria-hidden="true" size={16}/></button>
              <div id="secondary-nav" className={`flex min-w-0 flex-col gap-1 border-t border-slate-100 pt-2 xl:absolute xl:right-0 xl:top-[calc(100%+6px)] xl:z-50 xl:w-64 xl:max-h-[75dvh] xl:overflow-auto xl:rounded-xl xl:border xl:border-slate-200 xl:bg-white xl:p-2 xl:shadow-lg ${moreOpen?"xl:flex":"xl:hidden"}`}>{secondary.map(navLink)}</div>
            </div>
          </nav>
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2 xl:border-0 xl:pt-0">
            <PwaInstall variant="nav" />
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold">
              {(["en","te"] as const).map(l=><button type="button" key={l} aria-pressed={lang===l} onClick={()=>setLang(l)} className={`min-h-10 rounded-md px-3 ${lang===l?"bg-white text-brand-900 shadow-sm":"text-slate-600"}`}>{l==="en"?"EN":"తెలుగు"}</button>)}
            </div>
            {user?<div className="flex min-w-0 flex-wrap gap-2">
              <Link onClick={close} href={profile} className="rr-button rr-primary max-w-40"><UserRound size={16} className="shrink-0" aria-hidden="true"/><span className="truncate">{user.name.split(" ")[0]}</span></Link>
              <button type="button" onClick={()=>{setLogoutError(false);void logout().then(close).catch(()=>setLogoutError(true));}} className="rr-button rr-outline px-3" title={t("logout")} aria-label={t("logout")}><LogOut size={18}/></button>
            </div>:<div className="flex gap-2"><Link href="/login" onClick={close} className="rr-button rr-outline">{t("login")}</Link><Link href="/signup" onClick={close} className="rr-button rr-primary">{t("signup")}</Link></div>}
          </div>
        </div>
      </div>
      {logoutError&&<p role="alert" className="rr-error mx-auto max-w-7xl">{tr("Unable to sign out. Please try again.","లాగౌట్ కాలేదు. మళ్లీ ప్రయత్నించండి.")}</p>}
    </header>
    {showDock&&!menuOpen&&<nav aria-label={tr("Quick navigation","త్వరిత నావిగేషన్")} className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] shadow-sm md:hidden">
      {dock.map(({href,label,icon:Icon})=><Link key={href} href={href} aria-current={active(href)?"page":undefined} className={`flex min-h-16 min-w-0 flex-col items-center justify-center gap-1 px-1 py-2 text-center text-[11px] font-semibold leading-tight ${active(href)?"text-brand-900":"text-slate-600"}`}><Icon size={21} aria-hidden="true"/><span className="[overflow-wrap:anywhere]">{label}</span></Link>)}
    </nav>}
  </>;
}

