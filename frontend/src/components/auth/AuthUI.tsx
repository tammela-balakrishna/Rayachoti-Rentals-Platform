"use client";
import Link from "next/link";
import { Eye, EyeOff, ArrowLeft, LoaderCircle } from "lucide-react";
import { useId, useState, type ComponentProps, type ReactNode } from "react";
import { useAppContext } from "@/components/LanguageProvider";
import { BrandMark } from "@/components/BrandMark";
import { authConfigured } from "@/lib/auth";
export function useAuthText() {
  const { lang } = useAppContext();
  return (en: string, te: string) => (lang === "te" ? te : en);
}
export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  const t = useAuthText();
  const { lang, setLang } = useAppContext();
  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-4 sm:px-8">
      <header className="flex items-center justify-between gap-2 py-5">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-sm font-semibold text-brand-700"
        >
          <ArrowLeft className="h-4 w-4" />
          {t("Browse rentals", "అద్దె ఇళ్లు చూడండి")}
        </Link>
        <div className="flex rounded-full border bg-white p-1 text-sm">
          <button
            aria-pressed={lang === "en"}
            onClick={() => setLang("en")}
            className={
              lang === "en"
                ? "rounded-full bg-brand-100 px-3 py-1 font-semibold"
                : "px-3 py-1"
            }
          >
            EN
          </button>
          <button
            aria-pressed={lang === "te"}
            onClick={() => setLang("te")}
            className={
              lang === "te"
                ? "rounded-full bg-brand-100 px-3 py-1 font-semibold"
                : "px-3 py-1"
            }
          >
            తెలుగు
          </button>
        </div>
      </header>
      <div className="grid flex-1 items-center justify-center gap-8 py-3 sm:py-8 lg:grid-cols-[1fr_440px] lg:gap-14">
        <aside className="hidden rounded-2xl bg-brand-900 p-10 text-white lg:block">
          <BrandMark className="mb-8 h-16 w-16"/>
          <p className="text-sm font-semibold text-emerald-100">Rayachoti Rentals</p>
          <h2 className="mt-3 text-4xl font-bold leading-tight">{t("Find your next home in Rayachoti.","రాయచోటిలో మీ తదుపరి ఇంటిని కనుగొనండి.")}</h2>
          <p className="mt-5 max-w-sm text-base leading-relaxed text-emerald-100">{t("Find houses, rooms and shops. Connect with property owners directly, without brokerage.","ఇళ్లు, గదులు, దుకాణాలు కనుగొనండి. బ్రోకరేజ్ లేకుండా యజమానులను నేరుగా సంప్రదించండి.")}</p>
        </aside>
        <section className="rr-surface w-full max-w-md p-5 sm:p-8">
          <Link href="/" className="mb-6 flex items-center gap-3">
            <BrandMark className="h-12 w-12" />
            <span>
              <span className="block font-extrabold text-[#064E3B]">
                Rayachoti Rentals
              </span>
              <span className="block text-xs text-slate-500">
                Operated by Bala Tech IT Solutions
              </span>
            </span>
          </Link>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            {title}
          </h1>
          {subtitle && (
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              {subtitle}
            </p>
          )}
          <div className="mt-6 space-y-4">
            {!authConfigured ? (
              <Notice error>
                {t(
                  "Authentication is not configured. Please contact support.",
                  "ప్రామాణీకరణ కాన్ఫిగర్ కాలేదు. సహాయం కోసం సంప్రదించండి.",
                )}
              </Notice>
            ) : (
              children
            )}
          </div>
        </section>
      </div>
      <footer className="flex flex-wrap justify-center gap-4 py-6 text-xs text-slate-600">
        <Link href="/terms-and-conditions" className="underline">
          {t("Terms", "నిబంధనలు")}
        </Link>
        <Link href="/privacy-policy" className="underline">
          {t("Privacy", "గోప్యత")}
        </Link>
        <Link href="/contact" className="underline">
          {t("Help", "సహాయం")}
        </Link>
      </footer>
    </div>
  );
}
export function Field({
  label,
  type = "text",
  ...props
}: ComponentProps<"input"> & { label: string }) {
  const id = useId(),
    [show, setShow] = useState(false),
    t = useAuthText();
  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className="block text-sm font-semibold text-slate-700"
      >
        {label}
      </label>
      <div className="relative">
        <input
          {...props}
          id={id}
          type={type === "password" && show ? "text" : type}
          className="rr-input"
          style={type === "password" ? { paddingRight: "3rem" } : undefined}
        />
        {type === "password" && (
          <button
            type="button"
            aria-label={
              show
                ? t("Hide password", "పాస్‌వర్డ్ దాచండి")
                : t("Show password", "పాస్‌వర్డ్ చూపించండి")
            }
            aria-pressed={show}
            onClick={() => setShow(!show)}
            className="absolute right-0 top-0 flex h-11 w-11 items-center justify-center rounded-lg bg-slate-50 text-slate-600"
          >
            {show ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        )}
      </div>
    </div>
  );
}
export function Action({
  children,
  busy = false,
  secondary = false,
  disabled,
  ...props
}: ComponentProps<"button"> & { busy?: boolean; secondary?: boolean }) {
  return (
    <button
      {...props}
      disabled={disabled || busy}
      className={
        "rr-button w-full " +
        (secondary
          ? "rr-outline"
          : "rr-primary")
      }
    >
      {busy && <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}
export function Notice({
  children,
  error = false,
}: {
  children: ReactNode;
  error?: boolean;
}) {
  return (
    <p
      role={error ? "alert" : "status"}
      className={
        "rounded-xl border p-3 text-sm leading-relaxed " +
        (error
          ? "border-red-200 bg-red-50 text-red-800"
          : "border-brand-200 bg-brand-50 text-brand-900")
      }
    >
      {children}
    </p>
  );
}
export function AuthLink({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <Link
      href={href}
      className="font-semibold text-brand-700 underline underline-offset-2"
    >
      {children}
    </Link>
  );
}
