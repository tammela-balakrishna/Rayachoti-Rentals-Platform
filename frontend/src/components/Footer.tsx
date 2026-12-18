"use client";

import Link from "next/link";
import { Building2, MapPin, ShieldCheck } from "lucide-react";
import { RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";
import { useAppContext } from "./LanguageProvider";

export function Footer() {
  const { user } = useAppContext();
  const isOwner = user?.role === "landlord" || user?.role === "admin";
  const isVerifier = user?.role === "field_agent" || user?.role === "admin";

  return (
    <footer className="mt-10 sm:mt-20 border-t border-slate-800 bg-brand-900 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 sm:py-14">
        <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white">
                <Building2 className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">
                  Rayachoti Rentals Platform
                </h3>
                <p className="text-[11px] text-slate-400">
                  Bala Tech IT Solution
                </p>
              </div>
            </div>
            <p className="mt-4 text-sm leading-relaxed text-slate-400">
              Hyper-local zero-brokerage rental marketplace serving families,
              students, and businesses across Rayachoti, Annamayya District,
              Andhra Pradesh.
            </p>
            <div className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              On-Site Field Verification Available
            </div>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Explore Rayachoti Colonies
            </h4>
            <ul className="mt-4 grid grid-cols-2 gap-2 text-sm">
              {RAYACHOTI_NEIGHBORHOODS.slice(0, 8).map((area) => (
                <li key={area.slug}>
                  <Link
                    href={`/rentals/rayachoti/${area.slug}`}
                    className="inline-flex min-w-0 min-h-9 items-center gap-1.5 text-slate-400 transition hover:text-white"
                  >
                    <MapPin className="h-3 w-3 shrink-0 text-saffron-400" />
                    <span className="break-words">{area.nameEn}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Quick Links
            </h4>
            <ul className="mt-4 space-y-2 text-sm">
              <li>
                <Link
                  href="/"
                  className="text-slate-400 transition hover:text-white"
                >
                  Browse Rayachoti Rentals
                </Link>
              </li>
              {(!user || isOwner) && (
                <li>
                  <Link
                    href="/dashboard"
                    className="text-slate-400 transition hover:text-white"
                  >
                    {isOwner ? "Owner Dashboard & Plans" : "Post a Property (Owners)"}
                  </Link>
                </li>
              )}
              {!user && (
                <li>
                  <Link
                    href="/login"
                    className="text-slate-400 transition hover:text-white"
                  >
                    Sign In / Create Account
                  </Link>
                </li>
              )}
              {user?.role === "admin" && <li><Link href="/admin/grievances" className="text-slate-300 hover:text-white">Manage grievances</Link></li>}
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
                    Field Agent Verification Queue
                  </Link>
                </li>
              )}
            </ul>
          </div>
        </div>

        <nav aria-label="Legal policies" className="mt-10 flex flex-wrap gap-x-6 gap-y-3 border-t border-white/15 pt-6 text-sm text-slate-300">
          {[["terms-and-conditions","Terms & Conditions"],["privacy-policy","Privacy"],["refund-policy","Refund & Cancellation"],["service-policy","Pricing & Delivery"],["listing-policy","Listing Policy"],["disclaimer","Disclaimer"],["cookie-policy","Cookie Policy"],["contact","Contact & Grievances"]].map(([slug,label]) => <Link key={slug} href={`/${slug}`} className="hover:text-white hover:underline">{label}</Link>)}
        </nav>
        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-slate-800/80 pt-6 text-xs text-slate-500 sm:flex-row sm:items-center">
          <p>
            © {new Date().getFullYear()} Bala Tech IT Solution • Rayachoti,
            Annamayya District, AP.
          </p>
          <p>Direct Owner-to-Tenant Housing Platform</p>
        </div>
      </div>
    </footer>
  );
}
