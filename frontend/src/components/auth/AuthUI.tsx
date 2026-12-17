"use client";
import Link from "next/link";
import { Building2, Eye, EyeOff, ArrowLeft, LoaderCircle } from "lucide-react";
import { useId, useState, type ComponentProps, type ReactNode } from "react";
import { useAppContext } from "@/components/LanguageProvider";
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
      <div className="flex flex-1 items-center justify-center py-3 sm:py-8">
        <section className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-5 shadow-card sm:p-8">
          <Link href="/" className="mb-6 flex items-center gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white">
              <Building2 className="h-6 w-6" />
            </span>
            <span>
              <span className="block font-extrabold text-slate-900">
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
          className="min-h-11 w-full rounded-xl border border-slate-300 bg-slate-50 px-3 py-2.5 text-base text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-200 disabled:bg-slate-100 disabled:text-slate-500"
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
            className="absolute right-1 top-1 flex h-10 w-10 items-center justify-center rounded-lg bg-slate-50 text-slate-600"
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
        "flex min-h-11 w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition disabled:opacity-50 " +
        (secondary
          ? "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
          : "bg-brand-700 text-white hover:bg-brand-600")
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
