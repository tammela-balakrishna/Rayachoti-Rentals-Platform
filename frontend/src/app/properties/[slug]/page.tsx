import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  BadgeCheck,
  Check,
  Eye,
  Home,
  IndianRupee,
  Layers,
  MapPin,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { ContactRevealCard } from "@/components/ContactRevealCard";
import { fetchPropertyDetailSSR } from "@/lib/api";
import { AMENITY_KEYS, formatINR } from "@/lib/rayachoti";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const property = await fetchPropertyDetailSSR(slug);
  if (!property) {
    return { title: "Property Not Found" };
  }
  return {
    title: `${property.title} — ${formatINR(property.rent_amount)}/mo`,
    description: `${property.bhk_type} for rent in ${property.neighborhood}, Rayachoti. Deposit ${formatINR(property.security_deposit)}. Preferred: ${property.target_tenant}.`,
  };
}

export default async function PropertyDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const property = await fetchPropertyDetailSSR(slug);
  if (!property) {
    notFound();
  }

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "RealEstateListing",
    name: property.title,
    description: property.description || property.title,
    address: {
      "@type": "PostalAddress",
      streetAddress: property.full_address,
      addressLocality: "Rayachoti",
      addressRegion: "Andhra Pradesh",
      addressCountry: "IN",
    },
    offers: {
      "@type": "Offer",
      price: property.rent_amount,
      priceCurrency: "INR",
    },
  };

  return (
    <div className="space-y-6">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-stone-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Rayachoti Listings
        </Link>
        <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
          <Eye className="h-3.5 w-3.5" /> {property.view_count} views
        </span>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-4 sm:space-y-6 lg:col-span-2">
          <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-card">
            {property.images.length > 0 ? (
              <div className="grid grid-cols-2 gap-2 p-2 sm:gap-3 sm:p-3">
                {property.images.map((url, idx) => (
                  <img
                    key={url}
                    src={url}
                    alt={`${property.title} photo ${idx + 1}`}
                    className={`w-full rounded-2xl object-cover ${
                      idx === 0 ? "col-span-2 aspect-[4/3] sm:aspect-auto sm:h-80" : "h-24 sm:h-48"
                    }`}
                  />
                ))}
              </div>
            ) : (
              <div className="flex h-48 sm:h-72 flex-col items-center justify-center bg-gradient-to-br from-brand-50 to-saffron-50 text-slate-400">
                <Home className="h-12 w-12 text-brand-600/50" />
                <p className="mt-2 text-xs font-medium text-slate-500">
                  No photos uploaded yet
                </p>
              </div>
            )}

            {property.video_url && (
              <div className="border-t border-slate-200 p-4">
                <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                  Property Walkthrough Video
                </p>
                <video
                  src={property.video_url}
                  controls
                  className="max-h-80 w-full rounded-2xl bg-black"
                />
              </div>
            )}
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-4 shadow-card sm:p-8">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-slate-900 px-3 py-1 text-xs font-bold text-white">
                {property.bhk_type}
              </span>
              {property.is_verified && (
                <span className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1 text-xs font-bold text-white">
                  <BadgeCheck className="h-3.5 w-3.5" /> Bala Tech Verified
                </span>
              )}
              {!property.is_verified && property.plan_tier !== "Free" && (
                <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-xs font-bold text-brand-700">
                  <Sparkles className="h-3.5 w-3.5" /> Featured Listing
                </span>
              )}
            </div>

            <h1 className="mt-4 break-words text-2xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              {property.title}
            </h1>

            <p className="mt-2 flex items-center gap-1.5 text-sm font-medium text-slate-600">
              <MapPin className="h-4 w-4 shrink-0 text-saffron-600" />
              {property.neighborhood}
              {property.landmark ? ` • ${property.landmark}` : ""}
            </p>

            <div className="mt-5 grid grid-cols-2 gap-2 sm:gap-3 md:grid-cols-4">
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <IndianRupee className="h-3 w-3 text-brand-600" /> Rent
                </p>
                <p className="mt-1 break-words text-base sm:text-lg font-extrabold text-slate-900">
                  {formatINR(property.rent_amount)}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Deposit
                </p>
                <p className="mt-1 break-words text-base sm:text-lg font-extrabold text-slate-900">
                  {formatINR(property.security_deposit)}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <Users className="h-3 w-3 text-brand-600" /> Tenant
                </p>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {property.target_tenant}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <Layers className="h-3 w-3 text-brand-600" /> Furnishing
                </p>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {property.furnishing}
                </p>
              </div>
            </div>

            <a href="#owner-contact" className="mt-4 flex min-h-11 items-center justify-center rounded-xl bg-brand-700 px-4 text-sm font-bold text-white lg:hidden">Contact owner</a>
            {property.description && (
              <div className="mt-7 border-t border-stone-100 pt-6">
                <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                  About This Property
                </h2>
                <p className="mt-2.5 whitespace-pre-line [overflow-wrap:anywhere] text-sm leading-relaxed text-slate-700">
                  {property.description}
                </p>
              </div>
            )}

            <div className="mt-6 border-t border-stone-100 pt-6">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                Full Address
              </h2>
              <p className="mt-2 [overflow-wrap:anywhere] text-sm font-medium text-slate-700">
                {property.full_address}
              </p>
            </div>

            <div className="mt-6 border-t border-stone-100 pt-6">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                Amenities Included
              </h2>
              <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
                {AMENITY_KEYS.map((amenity) => {
                  const enabled = Boolean(property.amenities[amenity.key]);
                  return (
                    <div
                      key={amenity.key}
                      className={`flex items-center gap-2.5 rounded-2xl border px-3.5 py-2.5 text-xs font-semibold ${
                        enabled
                          ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                          : "border-stone-100 bg-stone-50 text-slate-400"
                      }`}
                    >
                      <span
                        className={`flex h-5 w-5 items-center justify-center rounded-full ${
                          enabled
                            ? "bg-emerald-600 text-white"
                            : "bg-stone-200 text-stone-400"
                        }`}
                      >
                        <Check className="h-3 w-3" />
                      </span>
                      {amenity.labelEn}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>

        <aside id="owner-contact" className="min-w-0 scroll-mt-24 space-y-4 lg:sticky lg:top-24 lg:self-start">
          <ContactRevealCard
            propertyId={property.id}
            ownerName={property.owner.name}
            isPhoneVerified={property.owner.is_phone_verified}
          />
          <div className="rounded-3xl border border-emerald-200/80 bg-emerald-50/70 p-5 text-xs text-emerald-950">
            <p className="flex items-center gap-1.5 font-bold">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              Bala Tech Safe Renting Tip
            </p>
            <p className="mt-1.5 leading-relaxed text-emerald-900/90">
              Always visit the property in person before paying any advance.
              Listings marked <strong>Bala Tech Verified</strong> have been
              physically checked by our Rayachoti field executive.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
