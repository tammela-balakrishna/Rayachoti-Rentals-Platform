"use client";

import { Camera, PhoneCall, ShieldCheck } from "lucide-react";
import { useAppContext } from "./LanguageProvider";

export function TrustBannerSection() {
  const { lang } = useAppContext();

  const steps =
    lang === "te"
      ? [
          {
            icon: Camera,
            title: "1. నిజమైన ఫోటోలు & వివరాలు",
            desc: "ఇంటి యజమానులు నేరుగా లేదా మా రాయచోటి టీమ్ సహాయంతో స్పష్టమైన ఫోటోలు మరియు వివరాలు పొందుపరుస్తారు.",
          },
          {
            icon: ShieldCheck,
            title: "2. భౌతిక తనిఖీ & వెరిఫైడ్ బ్యాడ్జ్",
            desc: "బాలా టెక్ వెరిఫైడ్ బ్యాడ్జ్ ఉన్న ప్రతి ప్రాపర్టీని మా ఫీల్డ్ ఎగ్జిక్యూటివ్‌లు స్వయంగా పరిశీలిస్తారు.",
          },
          {
            icon: PhoneCall,
            title: "3. బ్రోకరేజ్ లేని నేరుగా కాల్ / వాట్సాప్",
            desc: "మధ్యవర్తులు లేరు. అద్దెదారులు నేరుగా యజమానితో ఫోన్ లేదా వాట్సాప్‌లో మాట్లాడవచ్చు.",
          },
        ]
      : [
          {
            icon: Camera,
            title: "1. Genuine Photos & Colony Details",
            desc: "Browse verified 1BHK–4BHK homes and shops with exact landmarks, rent, deposit, and water details.",
          },
          {
            icon: ShieldCheck,
            title: "2. On-Site Rayachoti Verification",
            desc: "Listings marked Bala Tech Verified have been inspected in person by our local field team.",
          },
          {
            icon: PhoneCall,
            title: "3. Zero-Brokerage Call & WhatsApp",
            desc: "No middlemen or broker commissions. Connect directly with verified local property owners.",
          },
        ];

  return (
    <section className="mt-14 rounded-3xl border border-slate-200/90 bg-white p-6 shadow-card sm:p-10">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">
            Safe Local Renting
          </p>
          <h2 className="mt-1 text-xl font-extrabold text-slate-900 sm:text-2xl">
            {lang === "te"
              ? "బాలా టెక్ వెరిఫైడ్ ఎలా పనిచేస్తుంది?"
              : "Why Tenants Trust Rayachoti Rentals"}
          </h2>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {steps.map((step) => {
          const Icon = step.icon;
          return (
            <div
              key={step.title}
              className="rounded-2xl border border-stone-100 bg-canvas p-4 sm:p-6"
            >
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="mt-3.5 text-sm font-bold text-slate-900">
                {step.title}
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                {step.desc}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
