"use client";

import Link from "next/link";
import {useState} from "react";
import { usePathname } from "next/navigation";
import {
  Building2,
  LayoutDashboard,
  LogOut,
  PlusCircle,
  ShieldCheck,
} from "lucide-react";
import { useAppContext } from "./LanguageProvider";

export function Header() {
  const pathname = usePathname();
  const [logoutError,setLogoutError]=useState(false);
  const { lang, setLang, t, user, logout } = useAppContext();

  const isOwner = user?.role === "landlord" || user?.role === "admin";
  const isVerifier = user?.role === "field_agent" || user?.role === "admin";
  const isGuest = !user;

  const navLinkClass = (active: boolean) =>
    `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition ${
      active
        ? "bg-brand-50 text-brand-700 font-semibold"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-stone-200/80 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between flex-wrap gap-3 px-4 py-3 sm:px-6">
        <Link href="/" className="group flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-700 to-brand-500 text-white shadow-sm ring-1 ring-brand-700/20 transition group-hover:scale-105">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-extrabold tracking-tight text-slate-900">
              {t("brandName")}
            </p>
            <p className="text-[11px] font-medium text-slate-500">
              {t("operatedBy")}
            </p>
          </div>
        </Link>

        <nav className="order-last flex w-full items-center gap-1.5 overflow-x-auto pb-1 no-scrollbar md:order-none md:w-auto md:pb-0">
          <Link href="/" className={navLinkClass(pathname === "/")}>
            {t("browseHomes")}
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
              className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3.5 py-1.5 text-sm font-semibold text-emerald-700 transition hover:bg-emerald-100"
            >
              <ShieldCheck className="h-4 w-4" />
              {t("fieldVerify")}
            </Link>
          )}
        </nav>

        <div className="ml-auto flex items-center gap-2.5">
          {/* Segmented Bilingual Pill */}
          <div className="inline-flex rounded-full border border-stone-200 bg-stone-100/80 p-0.5 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setLang("en")}
              className={`rounded-full px-2.5 py-1 transition ${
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
              className={`rounded-full px-2.5 py-1 transition ${
                lang === "te"
                  ? "bg-white text-brand-700 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              తెలుగు
            </button>
          </div>

          {user ? (
            <div className="flex items-center gap-2">
              <Link
                href={
                  user.role === "admin"
                    ? "/admin"
                    : isVerifier
                      ? "/admin/verifications"
                      : isOwner
                        ? "/dashboard"
                        : "/"
                }
                className="inline-flex items-center gap-2 rounded-full bg-brand-700 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-600"
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/20 text-[11px] font-bold">
                  {user.name.charAt(0).toUpperCase()}
                </span>
                <span className="hidden sm:inline">{user.name.split(" ")[0]}</span>
                <LayoutDashboard className="h-3.5 w-3.5 sm:hidden" />
              </Link>
              <button
                type="button"
                onClick={()=>{setLogoutError(false);void logout().catch(()=>setLogoutError(true));}}
                className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-stone-200 text-slate-500 transition hover:bg-red-50 hover:text-red-600"
                title={t("logout")}
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <Link
                href="/login"
                className="rounded-full border border-stone-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-stone-50"
              >
                {t("login")}
              </Link>
              <Link
                href="/signup"
                className="inline-flex items-center gap-1 rounded-full bg-brand-700 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-600"
              >
                <PlusCircle className="hidden h-3.5 w-3.5 sm:inline" />
                {t("signup")}
              </Link>
            </div>
          )}
        </div>
      </div>
      {logoutError&&<p role="alert" className="mx-auto max-w-7xl px-4 pb-2 text-sm text-red-700">Unable to sign out. Please try again.</p>}
    </header>
  );
}
