"use client";

import { ArrowRight, CheckCircle2, Crown, ShieldCheck, Sparkles } from "lucide-react";
import { formatINR } from "@/lib/rayachoti";
import type { OwnerPlan } from "@/lib/types";
import { useAppContext } from "./LanguageProvider";

const FALLBACK_PLANS: OwnerPlan[] = [
  {
    tier: "Free",
    name_en: "Basic Free Listing",
    name_te: "ఉచిత లిస్టింగ్",
    price_paise: 0,
    price_inr: 0,
    duration_days: 30,
    max_photos: 5,
    video_allowed: false,
    verified_badge: false,
    priority_rank: 3,
    features: [
      "Up to 1 active free listing per phone number",
      "Up to 5 property photos",
      "Standard search listing for 30 days",
    ],
  },
  {
    tier: "Boost",
    name_en: "Premium Boost Plan",
    name_te: "ప్రీమియం బూస్ట్ ప్లాన్",
    price_paise: 29900,
    price_inr: 299,
    duration_days: 30,
    max_photos: 12,
    video_allowed: true,
    verified_badge: false,
    priority_rank: 2,
    features: [
      "Priority placement above all Free listings",
      "Featured Boost badge across Rayachoti searches",
      "Up to 12 photos + 1 walkthrough video",
      "Owner lead & phone reveal insights",
    ],
  },
  {
    tier: "Assisted",
    name_en: "Assisted Field Plan",
    name_te: "అసిస్టెడ్ ఫీల్డ్ ప్లాన్",
    price_paise: 99900,
    price_inr: 999,
    duration_days: 45,
    max_photos: 20,
    video_allowed: true,
    verified_badge: true,
    priority_rank: 1,
    features: [
      "Top #1 priority ranking across Rayachoti",
      "Bala Tech Field Agent physical verification visit",
      "Official 'Bala Tech Verified' badge",
      "Professional photo & walkthrough video shoot",
    ],
  },
];

export function OwnerPlansSection({
  plans,
  inDashboard = false,
}: {
  plans: OwnerPlan[];
  inDashboard?: boolean;
}) {
  const { lang, t } = useAppContext();
  const displayPlans = plans.length > 0 ? plans : FALLBACK_PLANS;

  return (
    <section id="owner-plans" className="mt-9 scroll-mt-24 sm:mt-16">
      <div className="mx-auto max-w-2xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-saffron-100 px-3 py-1 text-xs font-bold text-saffron-700">
          <Crown className="h-3.5 w-3.5" />
          Monetization &amp; Owner Upgrades
        </span>
        <h2 className="mt-3 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
          {t("plansHeading")}
        </h2>
        <p className="mt-2 text-sm text-slate-600">{t("plansSubheading")}</p>
      </div>

      <div className="mt-6 grid items-stretch gap-4 sm:mt-10 lg:grid-cols-3">
        {displayPlans.map((plan) => {
          const isAssisted = plan.tier === "Assisted";
          const isBoost = plan.tier === "Boost";
          return (
            <div
              key={plan.tier}
              className={`relative flex min-w-0 flex-col rounded-3xl p-4 sm:p-7 transition ${
                isAssisted
                  ? "bg-gradient-to-br from-slate-900 via-brand-900 to-emerald-950 text-white shadow-xl ring-2 ring-emerald-500/40"
                  : isBoost
                    ? "border-2 border-brand-600 bg-white shadow-card"
                    : "border border-slate-200 bg-white shadow-sm"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span
                  className={`text-xs font-bold uppercase tracking-wider ${
                    isAssisted ? "text-emerald-300" : "text-slate-500"
                  }`}
                >
                  {plan.tier} Tier
                </span>
                {isAssisted && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500 px-2.5 py-0.5 text-[11px] font-bold text-slate-950">
                    <ShieldCheck className="h-3 w-3" /> Best Value
                  </span>
                )}
                {isBoost && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-bold text-brand-700">
                    <Sparkles className="h-3 w-3" /> Popular
                  </span>
                )}
              </div>

              <h3
                className={`mt-2.5 text-lg font-extrabold ${
                  isAssisted ? "text-white" : "text-slate-900"
                }`}
              >
                {lang === "te" ? plan.name_te : plan.name_en}
              </h3>

              <div className="mt-4 flex items-baseline gap-1.5">
                <span
                  className={`text-4xl font-extrabold tracking-tight ${
                    isAssisted ? "text-white" : "text-slate-900"
                  }`}
                >
                  {plan.price_inr === 0 ? "Free" : formatINR(plan.price_inr)}
                </span>
                <span
                  className={`text-xs font-medium ${
                    isAssisted ? "text-slate-300" : "text-slate-500"
                  }`}
                >
                  / {plan.duration_days} days
                </span>
              </div>

              <ul
                className={`mt-6 flex-1 space-y-3 text-sm ${
                  isAssisted ? "text-slate-200" : "text-slate-700"
                }`}
              >
                {plan.features.map((feat) => (
                  <li key={feat} className="flex items-start gap-2.5">
                    <CheckCircle2
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        isAssisted ? "text-emerald-400" : "text-emerald-600"
                      }`}
                    />
                    <span>{feat}</span>
                  </li>
                ))}
              </ul>

              <a
                href={inDashboard ? "#my-listings" : "/dashboard"}
                className={`mt-7 inline-flex items-center justify-center gap-2 rounded-full px-5 py-3 text-sm font-bold transition ${
                  isAssisted
                    ? "bg-emerald-500 text-slate-950 hover:bg-emerald-400"
                    : isBoost
                      ? "bg-brand-700 text-white hover:bg-brand-600"
                      : "bg-slate-900 text-white hover:bg-slate-800"
                }`}
              >
                {plan.price_inr === 0
                  ? inDashboard
                    ? "Included with Free Listings"
                    : "Post Free Listing"
                  : inDashboard
                    ? `Upgrade a Listing to ${plan.tier}`
                    : `Select ${plan.tier}`}
                <ArrowRight className="h-4 w-4" />
              </a>
            </div>
          );
        })}
      </div>
      <p className="mt-6 text-center text-sm text-slate-600">Review our <a href="/service-policy" className="font-semibold text-brand-700 underline">pricing and delivery policy</a> and <a href="/refund-policy" className="font-semibold text-brand-700 underline">refund and cancellation policy</a> before purchasing.</p>
    </section>
  );
}
