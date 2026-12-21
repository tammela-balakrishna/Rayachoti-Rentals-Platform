"use client";

import Link from "next/link";
import { MapPin, ShieldCheck } from "lucide-react";
import { RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";
import {PwaInstall} from "./PwaInstall";
import { BrandMark } from "./BrandMark";

export function Footer() {
  const { user,lang } = useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  const isOwner = user?.role === "landlord" || user?.role === "admin";
  const isVerifier = user?.role === "field_agent" || user?.role === "admin";

  return (
    <footer className="mt-10 sm:mt-12 border-t border-slate-800 bg-brand-900 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-7 sm:px-6 sm:py-9">
        <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <div className="flex items-center gap-2.5">
              <BrandMark variant="dark" className="h-11 w-11" />
              <div>
                <h3 className="text-base font-bold text-white">
                  Rayachoti Rentals
                </h3>
                <p className="text-[11px] text-slate-200">
                  Bala Tech IT Solutions
                </p>
              </div>
            </div>
            <p className="mt-4 text-sm leading-relaxed text-slate-200">
              {tr("Hyper-local zero-brokerage rental marketplace serving families, students, and businesses across Rayachoti, Annamayya District, Andhra Pradesh.","ఆంధ్రప్రదేశ్‌లోని రాయచోటి, అన్నమయ్య జిల్లాలో కుటుంబాలు, విద్యార్థులు, వ్యాపారాలకు బ్రోకరేజీ లేని స్థానిక అద్దె వేదిక.")}
            </p>
            <div className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              {tr("On-Site Field Verification Available","ఫీల్డ్ తనిఖీ అందుబాటులో ఉంది")}
            </div>
            <div><PwaInstall/></div>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              {tr("Explore Rayachoti Colonies","రాయచోటి ప్రాంతాలు")}
            </h4>
            <ul className="mt-4 grid grid-cols-2 gap-2 text-sm">
              {RAYACHOTI_NEIGHBORHOODS.slice(0, 8).map((area) => (
                <li key={area.slug}>
                  <Link
                    href={`/rentals/rayachoti/${area.slug}`}
                    className="inline-flex min-w-0 min-h-11 items-center gap-1.5 text-slate-200 transition hover:text-white"
                  >
                    <MapPin className="h-3 w-3 shrink-0 text-saffron-400" />
                    <span className="min-w-0 [overflow-wrap:anywhere]">{lang==="te"?area.nameTe:area.nameEn}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              {tr("Quick Links","ముఖ్యమైన లింకులు")}
            </h4>
            <ul className="mt-4 space-y-2 text-sm">
              <li><Link href="/affordability" className="text-slate-200 hover:text-white">{tr("Rental affordability calculator","అద్దె ఖర్చు అంచనా")}</Link></li>
              <li>
                <Link
                  href="/"
                  className="text-slate-200 transition hover:text-white"
                >
                  {tr("Browse Rayachoti Rentals","రాయచోటి అద్దె ఆస్తులు")}
                </Link>
              </li>
              {(!user || isOwner) && (
                <li>
                  <Link
                    href="/dashboard"
                    className="text-slate-200 transition hover:text-white"
                  >
                    {isOwner ? "Owner Dashboard & Plans" : "Post a Property (Owners)"}
                  </Link>
                </li>
              )}
              {!user && (
                <li>
                  <Link
                    href="/login"
                    className="text-slate-200 transition hover:text-white"
                  >
                    {tr("Sign In / Create Account","లాగిన్ / ఖాతా సృష్టించండి")}
                  </Link>
                </li>
              )}
              {user?.role === "admin" && <li><Link href="/admin/grievances" className="text-slate-300 hover:text-white">{tr("Manage grievances","ఫిర్యాదుల నిర్వహణ")}</Link></li>}
              {user?.role === "admin" && (
                <li>
                  <Link
                    href="/admin"
                    className="text-saffron-400 transition hover:text-saffron-300"
                  >
                    Admin Users &amp; Operations
                  </Link>
                </li>
              )}
              {isVerifier && (
                <li>
                  <Link
                    href="/admin/verifications"
                    className="text-emerald-400 transition hover:text-emerald-300"
                  >
                    {tr("Field Agent Verification Queue","ఫీల్డ్ ధృవీకరణ పనులు")}
                  </Link>
                </li>
              )}
            </ul>
          </div>
        </div>

        <nav aria-label="Legal policies" className="mt-10 flex flex-wrap gap-x-6 gap-y-3 border-t border-white/15 pt-6 text-sm text-slate-300">
          {[["terms-and-conditions","Terms & Conditions"],["privacy-policy","Privacy"],["refund-policy","Refund & Cancellation"],["service-policy","Pricing & Delivery"],["listing-policy","Listing Policy"],["disclaimer","Disclaimer"],["cookie-policy","Cookie Policy"],["contact","Contact & Grievances"]].map(([slug,label]) => <Link key={slug} href={`/${slug}`} className="hover:text-white hover:underline">{label}</Link>)}
        </nav>
        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-white/15 pt-6 text-xs text-slate-300 sm:flex-row sm:items-center">
          <p>
            © {new Date().getFullYear()} Bala Tech IT Solutions • Rayachoti,
            Annamayya District, AP.
          </p>
          <p>Direct Owner-to-Tenant Housing Platform</p>
        </div>
      </div>
    </footer>
  );
}
