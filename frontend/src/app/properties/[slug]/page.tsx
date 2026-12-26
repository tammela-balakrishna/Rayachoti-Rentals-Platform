import { RentalAffordability } from "@/components/RentalAffordability";
import { SimilarRentals } from "@/components/SimilarRentals";
import { RentalImage } from "@/components/RentalImage";
import {PropertyPassport} from "@/components/PropertyPassport";
import { UpcomingInterest } from "@/components/PropertyLifecycle";
import { VisitSchedulingCard } from "@/components/VisitScheduling";
import { AvailabilityLabel } from "@/components/AvailabilityLabel";
import { PropertyActions } from "@/components/PropertyActions";
import { PropertyViewTracker } from "@/components/PropertyViewTracker";
import { LocalText } from "@/components/LocalText";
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
  PhoneCall,
  CalendarDays,
  Layers,
  MapPin,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { RentalOperationsActions } from "@/components/RentalOperationsActions";
import { ContactRevealCard } from "@/components/ContactRevealCard";
import { fetchPropertyDetailSSR } from "@/lib/api";
import { AMENITY_KEYS, formatINR, rentalTypeLabel } from "@/lib/rayachoti";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const result = await fetchPropertyDetailSSR(slug);
  if (result.status !== "ok") {
    return { title: result.status === "not-found" ? "Property Not Found" : "Property Temporarily Unavailable",
      robots: { index: false, follow: true } };
  }
  const property = result.property;
  return {
    title: `${property.title} — ${formatINR(property.rent_amount)}/mo`,
    alternates:{canonical:"/properties/"+encodeURIComponent(property.slug)},
    openGraph:{title:property.title,description:`${property.bhk_type} · ${property.neighborhood} · ${formatINR(property.rent_amount)}/month`,images:property.images.filter(url=>/^https:\/\/res\.cloudinary\.com\//.test(url)).slice(0,1)},
    description: `${property.bhk_type} for rent in ${property.neighborhood}, Rayachoti. Deposit ${property.security_deposit===null?"not specified":formatINR(property.security_deposit)}. Preferred: ${property.target_tenant??"not specified"}.`,
  };
}

export default async function PropertyDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const result = await fetchPropertyDetailSSR(slug);
  if (result.status === "not-found") notFound();
  if (result.status === "unavailable") return (
    <section role="alert" className="mx-auto max-w-xl rounded-2xl border border-amber-200 bg-white p-6 text-center">
      <h1 className="text-xl font-bold text-slate-900"><LocalText en="Property details are temporarily unavailable" te="ఆస్తి వివరాలు తాత్కాలికంగా అందుబాటులో లేవు" /></h1>
      <p className="mt-2 text-sm text-slate-600"><LocalText en="Please try again shortly." te="దయచేసి కొద్దిసేపటి తర్వాత ప్రయత్నించండి." /></p>
      <div className="mt-4 flex flex-wrap justify-center gap-3">
        <a href={`/properties/${encodeURIComponent(slug)}`} className="rounded-xl bg-brand-700 px-4 py-3 font-semibold text-white"><LocalText en="Try again" te="మళ్లీ ప్రయత్నించండి" /></a>
        <Link href="/" className="rounded-xl border px-4 py-3 font-semibold"><LocalText en="Browse homes" te="ఇళ్లు చూడండి" /></Link>
      </div>
    </section>
  );
  const property = result.property;

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "RealEstateListing",
    name: property.title,
    description: property.description || property.title,
    address: {
      "@type": "PostalAddress",
      addressLocality: property.neighborhood + ", Rayachoti",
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
      <PropertyViewTracker id={property.id} title={property.title} />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-stone-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> <LocalText en="Back to Rayachoti Listings" te="రాయచోటి లిస్టింగ్స్‌కు తిరిగి వెళ్ళండి" />
        </Link>
        <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
          <Eye className="h-3.5 w-3.5" /> {property.view_count} <LocalText en="views" te="వీక్షణలు"/>
        </span>
      </div>


      <div className="grid items-start gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-4 sm:space-y-6 lg:col-span-2">
          <div className="rr-surface p-4 sm:p-6">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-brand-50 px-3 py-1 text-sm font-semibold text-brand-900"><LocalText en={property.bhk_type} te={rentalTypeLabel(property.bhk_type,"te")}/></span>
              {property.is_verified && <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-3 py-1 text-sm font-semibold text-brand-900"><BadgeCheck size={16}/><LocalText en="Bala Tech Verified" te="బాలా టెక్ ధృవీకరించింది"/></span>}
              {!property.is_verified && property.plan_tier !== "Free" && <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-3 py-1 text-sm font-semibold"><Sparkles size={16}/><LocalText en="Featured Listing" te="ప్రత్యేక ప్రకటన"/></span>}
            </div>
            <h1 className="mt-3 break-words text-2xl font-bold tracking-tight sm:text-4xl">{property.title}</h1>
            <p className="mt-2 flex items-start gap-2 text-sm text-slate-600"><MapPin size={17} className="shrink-0 text-brand-600"/><span>{property.neighborhood}{property.landmark?" · "+property.landmark:""}</span></p>
            <p className="mt-3 text-2xl font-bold text-brand-900">{formatINR(property.rent_amount)} <span className="text-base font-normal text-slate-600"><LocalText en="/ month" te="/ నెల"/></span></p>
            <div className="mt-3"><AvailabilityLabel property={property}/></div>
            {property.availability_state==="upcoming" && <div className="mt-3"><UpcomingInterest id={property.id}/></div>}
            <div className="mt-3"><PropertyActions id={property.id} slug={property.slug} share/></div>
          </div>
          <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-card">
            {property.images.length > 0 ? (
              <div className="grid grid-cols-2 gap-2 p-2 sm:gap-3 sm:p-3">
                {property.images.map((url, idx) => (
                  <RentalImage
                    key={url}
                    src={url}
                    widthHint={idx === 0 ? 960 : 480}
                    widths={idx === 0 ? [480, 960, 1440] : [480, 960]}
                    sizes={idx === 0 ? "(min-width: 1024px) 66vw, 100vw" : "(min-width: 1024px) 33vw, 50vw"}
                    loading={idx === 0 ? "eager" : "lazy"}
                    fetchPriority={idx === 0 ? "high" : "auto"}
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
                  <LocalText en="No photos uploaded yet" te="ఇంకా ఫోటోలు జోడించలేదు"/>
                </p>
              </div>
            )}

            {property.video_url && (
              <div className="border-t border-slate-200 p-4">
                <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <LocalText en="Property Walkthrough Video" te="ఇంటి వీడియో"/>
                </p>
                <video
                  src={property.video_url}
                  preload="none"
                  controls
                  className="max-h-80 w-full rounded-2xl bg-black"
                />
              </div>
            )}
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-4 shadow-card sm:p-8">
            <h2 className="rr-section-title"><LocalText en="Rental details" te="అద్దె వివరాలు"/></h2>
            <div className="mt-5 grid grid-cols-2 gap-2 sm:gap-3 md:grid-cols-4">
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <IndianRupee className="h-3 w-3 text-brand-600" /> <LocalText en="Rent" te="అద్దె"/>
                </p>
                <p className="mt-1 break-words text-base sm:text-lg font-extrabold text-slate-900">
                  {formatINR(property.rent_amount)}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  <LocalText en="Deposit" te="డిపాజిట్"/>
                </p>
                <p className="mt-1 break-words text-base sm:text-lg font-extrabold text-slate-900">
                  {property.security_deposit===null?<LocalText en="Contact owner" te="యజమానిని సంప్రదించండి"/>:formatINR(property.security_deposit)}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <Users className="h-3 w-3 text-brand-600" /> <LocalText en="Tenant" te="అద్దెదారు"/>
                </p>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {property.target_tenant??<LocalText en="Not specified" te="తెలియదు"/>}
                </p>
              </div>
              <div className="min-w-0 rounded-2xl border border-stone-100 bg-canvas p-3 sm:p-4">
                <p className="flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                  <Layers className="h-3 w-3 text-brand-600" /> <LocalText en="Furnishing" te="ఫర్నిచర్"/>
                </p>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {property.furnishing??<LocalText en="Not specified" te="తెలియదు"/>}
                </p>
              </div>
            </div>

            <div className="mt-3 rounded-2xl border border-emerald-100 bg-emerald-50 p-4">
              <p className="text-xs font-semibold text-emerald-900"><LocalText en="Estimated initial rent + deposit" te="మొదటి నెల అద్దె + డిపాజిట్ అంచనా" /></p>
              <p data-testid="owner-move-in-estimate" className="mt-1 text-xl font-extrabold text-emerald-950">{property.security_deposit===null?<LocalText en="Not specified" te="తెలియదు"/>:formatINR(property.rent_amount + property.security_deposit)}</p>
              <p className="mt-1 text-xs text-emerald-800"><LocalText en="Includes one month of rent and the stated deposit only. Confirm any additional charges with the owner." te="ఒక నెల అద్దె, పేర్కొన్న డిపాజిట్ మాత్రమే. ఇతర ఛార్జీలను యజమానితో నిర్ధారించుకోండి." /></p>
            </div>

            <details className="mt-4 rounded-xl border p-3"><summary className="min-h-11 cursor-pointer font-semibold text-brand-900"><LocalText en="Estimate your total rental costs" te="మొత్తం అద్దె ఖర్చు అంచనా"/></summary>{property.security_deposit===null?<p><LocalText en="Confirm the deposit with the owner before estimating total costs." te="మొత్తం ఖర్చు అంచనా ముందు డిపాజిట్‌ను నిర్ధారించండి."/></p>:<RentalAffordability rent={property.rent_amount} deposit={property.security_deposit}/>}</details>

            {property.description && (
              <div className="mt-7 border-t border-stone-100 pt-6">
                <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                  <LocalText en="About This Property" te="ఈ ఇంటి గురించి" />
                </h2>
                <p className="mt-2.5 whitespace-pre-line [overflow-wrap:anywhere] text-sm leading-relaxed text-slate-700">
                  {property.description}
                </p>
              </div>
            )}

            <div className="mt-6 border-t border-stone-100 pt-6">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                <LocalText en="Approximate location" te="సుమారు ప్రాంతం" />
              </h2>
              <p className="mt-2 [overflow-wrap:anywhere] text-sm font-medium text-slate-700">
                {property.neighborhood}, Rayachoti{property.landmark ? " • " + property.landmark : ""}. <LocalText en="Contact the owner for the exact address." te="ఖచ్చితమైన చిరునామా కోసం యజమానిని సంప్రదించండి." />
              </p>
              <div className="mt-3 flex flex-wrap gap-2"><Link className="rr-button rr-outline" href={"/discover?"+new URLSearchParams({neighborhood:property.neighborhood})}><LocalText en="Explore locality on map" te="ప్రాంతాన్ని మ్యాప్‌లో చూడండి"/></Link><Link href="/contact" className="rr-button rr-outline"><LocalText en="Report listing issue" te="లిస్టింగ్ సమస్యను నివేదించండి"/></Link></div>
            </div>

            <div className="mt-6 border-t border-stone-100 pt-6">
              <h2 className="text-sm font-extrabold uppercase tracking-wider text-slate-500">
                <LocalText en="Amenities Included" te="సౌకర్యాలు" />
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
                      <LocalText en={amenity.labelEn} te={amenity.labelTe} />
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
          <PropertyPassport id={property.id}/><SimilarRentals id={property.id} neighborhood={property.neighborhood} />
          <VisitSchedulingCard property={property}/>
        </div>

        <aside id="owner-contact" className="min-w-0 scroll-mt-24 space-y-4 lg:sticky lg:top-24 lg:self-start">
          <ContactRevealCard
            propertyId={property.id}
            propertySlug={property.slug}
            ownerName={property.owner.name}
            isPhoneVerified={property.owner.is_phone_verified}
          />
          <RentalOperationsActions id={property.id}/>
          <a href="#visit-scheduling" className="rr-button rr-outline hidden w-full lg:flex"><CalendarDays size={17}/><LocalText en="View visit times" te="సందర్శన సమయాలు చూడండి"/></a>
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-950">
            <p className="flex items-center gap-1.5 font-bold">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              <LocalText en="Safe renting" te="సురక్షితమైన అద్దె"/>
            </p>
            <p className="mt-1.5 leading-relaxed text-emerald-900/90">
              <LocalText en="Visit the property before paying an advance. A Bala Tech Verified badge means the property received a field inspection." te="అడ్వాన్స్ చెల్లించే ముందు ఇంటిని సందర్శించండి. బాలా టెక్ ధృవీకరణ బ్యాడ్జ్ అంటే ఫీల్డ్ తనిఖీ జరిగింది."/>
            </p>
          </div>
        </aside>
      </div>
      <nav aria-label="Property contact actions" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-2 gap-2 border-t border-slate-200 bg-white px-3 pt-2 pb-[calc(12px+env(safe-area-inset-bottom))] lg:hidden">
        <p className="col-span-2 text-center text-sm font-bold text-brand-900">{formatINR(property.rent_amount)} <LocalText en="/ month" te="/ నెల"/></p>
        <a href="#visit-scheduling" className="rr-button rr-outline"><CalendarDays size={17} className="shrink-0"/><LocalText en="Visit times" te="సందర్శన సమయాలు"/></a>
        <a href="#owner-contact" className="rr-button rr-primary"><PhoneCall size={17} className="shrink-0"/><LocalText en="Contact owner" te="యజమానిని సంప్రదించండి"/></a>
      </nav>
    </div>
  );
}

