"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import {
  Bell,
  LogOut,
  Menu,
  X,
  PlusCircle,
  ShieldCheck,
} from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { useDiscovery } from "./PropertyDiscoveryProvider";
import { clientApiFetch } from "@/lib/api";
import { BrandMark } from "./BrandMark";

export function Header() {
  const pathname = usePathname();
  const [logoutError,setLogoutError]=useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
        menuButton.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);
  const { lang, setLang, t, user, logout } = useAppContext();

  const { comparisonIds, savedIds } = useDiscovery();
  const [unread,setUnread]=useState<{id:string;count:number}|null>(null);
  useEffect(()=>{
    if(!user||!["tenant","landlord"].includes(user.role))return;
    const c=new AbortController();
    const load=()=>clientApiFetch<{unread:number}>("/api/v1/notifications/unread-count",{cache:"no-store",signal:c.signal}).then(r=>{
      if(!c.signal.aborted)setUnread({id:user.id,count:typeof r.unread==="number"?r.unread:0});
    }).catch(()=>{});
    void load();window.addEventListener("focus",load);window.addEventListener("rr-notification",load);
    return()=>{c.abort();window.removeEventListener("focus",load);window.removeEventListener("rr-notification",load);};
  },[user?.id,user?.role,pathname]);
  const unreadCount=unread?.id===user?.id?unread?.count??0:0;
  const isOwner = user?.role === "landlord" || user?.role === "admin";
  const isVerifier = user?.role === "field_agent" || user?.role === "admin";
  const isGuest = !user;

  const navLinkClass = (active: boolean) =>
    `min-h-11 flex items-center rounded-lg px-3 py-2 text-sm font-medium transition ${
      active
        ? "bg-brand-50 text-brand-700 font-semibold"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-stone-200/80 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-3 py-2 sm:px-6 xl:gap-3 xl:py-3">
        <Link href="/" onClick={() => setMenuOpen(false)} className="group flex min-w-0 flex-1 items-center gap-2 xl:flex-none xl:gap-3">
          <BrandMark className="h-11 w-11 transition group-hover:scale-105" />
          <div className="min-w-0">
            <p className="break-words text-sm sm:text-base font-extrabold tracking-tight text-[#064E3B]">
              {t("brandName")}
            </p>
            <p className="text-[10px] leading-tight font-medium text-slate-500 sm:text-[11px]">
              {t("operatedBy")}
            </p>
          </div>
        </Link>

        <button
          ref={menuButton}
          type="button"
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          aria-expanded={menuOpen}
          aria-controls="site-navigation"
          onClick={() => setMenuOpen((open) => !open)}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-stone-200 text-slate-700 xl:hidden"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
        <div id="site-navigation" className={`${menuOpen ? "flex" : "hidden"} max-h-[calc(100dvh-5rem)] w-full min-w-0 flex-col gap-3 overflow-y-auto overscroll-contain border-t border-stone-100 pt-2 xl:flex xl:max-h-none xl:w-auto xl:flex-1 xl:flex-row xl:flex-wrap xl:items-center xl:justify-end xl:overflow-visible xl:border-0 xl:pt-0`}
          onClick={(event) => { if ((event.target as HTMLElement).closest("a")) setMenuOpen(false); }}>
          <nav aria-label="Main navigation" className="flex min-w-0 flex-col gap-1 xl:flex-row xl:flex-wrap xl:items-center">
            <Link href="/" className={navLinkClass(pathname === "/")}>
              {t("browseHomes")}
            </Link>

            {(isGuest || user?.role === "tenant" || user?.role === "landlord") && (
              <Link href="/requirements" className={navLinkClass(pathname === "/requirements")}>
                {user?.role === "landlord" ? (lang === "te" ? "అద్దె అవసరాలు" : "Rental requests") : (lang === "te" ? "అద్దె ఇల్లు కావాలి" : "I need a rental")}
              </Link>
            )}

            {user?.role === "tenant" && <Link href="/my-rentals" className={navLinkClass(pathname === "/my-rentals")}>{lang === "te" ? "నా అద్దె ఆస్తులు" : "My rentals"}</Link>}

            {(isGuest || user?.role === "tenant") && (
              <Link href="/saved" className={navLinkClass(pathname === "/saved")}>
                {lang === "te" ? "సేవ్ చేసినవి" : "Saved"}{savedIds.length > 0 ? ` (${savedIds.length})` : ""}
              </Link>
            )}
            <Link href="/discover" className={navLinkClass(pathname === "/discover")}>{lang === "te" ? "స్మార్ట్ శోధన" : "Discover"}</Link>
            <Link href="/assistant" className={navLinkClass(pathname === "/assistant")}>{lang === "te" ? "అసిస్టెంట్" : "Ask AI"}</Link>
            {(user?.role === "tenant" || user?.role === "landlord") && <Link href="/notifications" className={navLinkClass(pathname === "/notifications")}><Bell className="mr-1 h-4 w-4" aria-hidden="true"/>{lang === "te" ? "అలర్ట్లు" : "Alerts"}{unreadCount>0?<span className="ml-1 rounded-full bg-emerald-700 px-1.5 text-xs text-white">{unreadCount>99?"99+":unreadCount}</span>:null}</Link>}
            {(user?.role === "tenant" || user?.role === "landlord") && <Link href="/visits" className={navLinkClass(pathname === "/visits")}>{lang === "te" ? "సందర్శనలు" : "Visits"}</Link>}
            <Link href="/compare" className={navLinkClass(pathname === "/compare")}>
              {lang === "te" ? "పోలిక" : "Compare"}{comparisonIds.length > 0 ? ` (${comparisonIds.length})` : ""}
            </Link>

            {(isOwner || isGuest) && (
              <Link
                href="/dashboard"
                className={navLinkClass(pathname === "/dashboard")}
              >
                {isOwner ? t("dashboard") : t("listProperty")}
              </Link>
            )}

            {isOwner && (
              <Link
                href="/dashboard#owner-plans"
                className={navLinkClass(false)}
              >
                {t("ownerPlans")}
              </Link>
            )}

            {user?.role === "admin" && (
              <Link
                href="/admin"
                className={navLinkClass(pathname === "/admin")}
              >
                Admin Console
              </Link>
            )}

            {isVerifier && (
              <Link
                href="/admin/verifications"
                className="inline-flex min-h-11 items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-2 text-sm font-semibold text-emerald-700 transition hover:bg-emerald-100"
              >
                <ShieldCheck className="h-4 w-4" />
                {t("fieldVerify")}
              </Link>
            )}
          </nav>

          <div className="flex flex-wrap items-center gap-2.5 border-t border-stone-100 pt-2 xl:border-0 xl:pt-0">
            {/* Segmented Bilingual Pill */}
            <div className="inline-flex rounded-full border border-stone-200 bg-stone-100/80 p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setLang("en")}
                aria-pressed={lang === "en"}
                className={`min-h-10 rounded-full px-3 py-1 transition ${
                  lang === "en"
                    ? "bg-white text-brand-700 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                EN
              </button>
              <button
                type="button"
                onClick={() => setLang("te")}
                aria-pressed={lang === "te"}
                className={`min-h-10 rounded-full px-3 py-1 transition ${
                  lang === "te"
                    ? "bg-white text-brand-700 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                తెలుగు
              </button>
            </div>

            {user ? (
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <Link
                  href={
                    user.role === "admin"
                      ? "/admin"
                      : isVerifier
                        ? "/admin/verifications"
                        : isOwner
                          ? "/dashboard"
                          : "/my-rentals"
                  }
                  className="inline-flex min-h-11 items-center gap-2 rounded-full bg-brand-700 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-600"
                >
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/20 text-[11px] font-bold">
                    {user.name.charAt(0).toUpperCase()}
                  </span>
                  <span className="break-all">{user.name.split(" ")[0]}</span>
                </Link>
                <button
                  type="button"
                  onClick={()=>{setLogoutError(false);void logout().then(()=>setMenuOpen(false)).catch(()=>setLogoutError(true));}}
                  className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-stone-200 text-slate-500 transition hover:bg-red-50 hover:text-red-600"
                  title={t("logout")}
                  aria-label={t("logout")}
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <Link
                  href="/login"
                  className="inline-flex min-h-11 items-center rounded-full border border-stone-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-stone-50"
                >
                  {t("login")}
                </Link>
                <Link
                  href="/signup"
                  className="inline-flex min-h-11 items-center gap-1 rounded-full bg-brand-700 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-600"
                >
                  <PlusCircle className="hidden h-3.5 w-3.5 sm:inline" />
                  {t("signup")}
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
      {logoutError&&<p role="alert" className="mx-auto max-w-7xl px-4 pb-2 text-sm text-red-700">Unable to sign out. Please try again.</p>}
    </header>
  );
}
