import type { Metadata } from "next";
import Link from "next/link";
import {RecentlyViewed} from "@/components/RecentlyViewed";
import { ListingPagination } from "@/components/ListingPagination";
import { LocalText } from "@/components/LocalText";
import { Suspense } from "react";
import { AlertCircle, Home, Map, Bell, Flag } from "lucide-react";
import { HomeBanner, LocalityExplorer } from "@/components/HomeBanner";
import { PropertyCard } from "@/components/PropertyCard";
import { SearchFilters } from "@/components/SearchFilters";
import { TrustBannerSection } from "@/components/TrustBannerSection";
import { fetchPropertiesSSR, searchFilterKey } from "@/lib/api";

export const metadata:Metadata={alternates:{canonical:"/"}};

export default async function HomePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const upcoming=Boolean(sp.upcoming_days);
  // Upcoming and current inventory are independent, so avoid serial network waits.
  const [result, current] = await Promise.all([
    fetchPropertiesSSR(sp),
    upcoming ? fetchPropertiesSSR({}) : Promise.resolve(null),
  ]);
  const { data, apiOffline, invalidFilters } = result;
  const countResult = current ?? result;
  const totals = countResult.apiOffline || countResult.invalidFilters ? undefined : countResult.data;

  return (
    <div className="min-w-0">
      <HomeBanner totalListings={totals?.total} verifiedListings={totals?.verified_total} />

      <div id="rental-search" className="mt-4 scroll-mt-24">
        <Suspense
          fallback={
            <div className="h-32 animate-pulse rounded-2xl bg-stone-200" />
          }
        >
          <SearchFilters key={searchFilterKey(sp)} />
        </Suspense>
      </div>

      {invalidFilters && <div role="alert" className="mt-4 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900"><LocalText en="Invalid search filters. Reset and try again." te="శోధన ఎంపికలు చెల్లవు. రీసెట్ చేసి మళ్లీ ప్రయత్నించండి."/></div>}
      {apiOffline && (
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold"><LocalText en="Listings are temporarily unavailable" te="లిస్టింగ్స్ తాత్కాలికంగా అందుబాటులో లేవు"/></p>
            <p className="mt-0.5 text-xs text-amber-800">
              <LocalText en="Please try again shortly." te="దయచేసి కొద్దిసేపటి తర్వాత ప్రయత్నించండి."/>
            </p>
          </div>
        </div>
      )}

      <section id="listings-grid" className="mt-6 scroll-mt-24 sm:mt-8">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              <LocalText en={upcoming?"Upcoming vacancies":"Live To-Let Radar"} te={upcoming?"త్వరలో అందుబాటులోకి వచ్చే ఇళ్లు":"లైవ్ టు-లెట్ రాడార్"} />
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              <LocalText en={upcoming?"Expected dates only — owner must confirm when vacant":"Owner-confirmed availability · Field inspection shown separately"} te={upcoming?"అంచనా తేదీలు మాత్రమే — ఖాళీ అయినప్పుడు యజమాని నిర్ధారించాలి":"యజమాని నిర్ధారించిన అందుబాటు · ఫీల్డ్ తనిఖీ వేరు"} />
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!apiOffline && !invalidFilters && <span role="status" className="text-sm font-medium text-slate-600">{data.total} <LocalText en={data.total === 1 ? "property" : "properties"} te="ఆస్తులు" /></span>}
            <Link href={"/discover?" + new URLSearchParams(Object.entries(sp).filter(([key,value])=>["upcoming_days","neighborhood","bhk_type","max_rent"].includes(key)&&typeof value==="string").map(([k,v])=>[k,v as string])).toString()} className="rr-button rr-outline"><Map aria-hidden="true" className="h-4 w-4"/><LocalText en="Map view" te="మ్యాప్ వీక్షణ"/></Link>
          </div>
        </div>

        {data.items.length > 0 ? (
          <div className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:gap-5">
            {data.items.map((property) => (
              <PropertyCard key={property.id} property={property} />
            ))}
          </div>
        ) : !apiOffline && !invalidFilters ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-6 sm:p-12 text-center shadow-sm">
            <Home className="mx-auto h-10 w-10 text-slate-400" />
            <h3 className="mt-3 text-base font-bold text-slate-900">
              <LocalText en="No matching rental properties found" te="సరిపోలే అద్దె ఆస్తులు దొరకలేదు"/>
            </h3>
            <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
              <LocalText en="Try changing your filters or tell local owners what you need." te="ఫిల్టర్లను మార్చండి లేదా మీ అవసరాలను స్థానిక యజమానులకు తెలియజేయండి."/>
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <Link href="/" className="rr-button rr-outline"><LocalText en="Clear filters" te="ఫిల్టర్లు తొలగించండి"/></Link>
              <Link href="/notifications" className="rr-button rr-outline"><Bell size={16} aria-hidden="true"/><LocalText en="Get alerts" te="అలర్ట్లు పొందండి"/></Link>
            </div>
          </div>
        ) : null}
        <div className="mt-5 flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
          <p className="text-sm font-medium text-emerald-950"><LocalText en="Can't find the rental you need? Let local owners respond to your requirements." te="మీకు కావాల్సిన అద్దె దొరకలేదా? మీ అవసరాలకు స్థానిక యజమానులు స్పందించే అవకాశం ఇవ్వండి." /></p>
          <Link href="/requirements" className="inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white"><LocalText en="I need a rental" te="అద్దె ఇల్లు కావాలి" /></Link>
        </div>
        <ListingPagination page={data.page} totalPages={data.total_pages} path="/" query={sp} />
      <div className="mt-5"><RecentlyViewed/></div>
      </section>

      <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-4 sm:p-6"><h2 className="text-lg font-bold"><LocalText en="Externally sourced rental references" te="ఇతర వేదికల అద్దె సమాచారం"/></h2><p className="mt-1 text-sm text-slate-600"><LocalText en="Admin-curated references; availability has not been confirmed." te="అడ్మిన్ సేకరించిన సమాచారం; అందుబాటు నిర్ధారించలేదు."/></p><Link href="/external-listings" className="rr-button rr-outline mt-3"><LocalText en="Browse rental references" te="అద్దె సమాచారం చూడండి"/></Link></div>
      <LocalityExplorer />
      <div className="mt-4 flex flex-wrap gap-2">
        <Link href="/reports" className="rr-button rr-outline"><Flag size={16} aria-hidden="true"/><LocalText en="Report a vacancy" te="ఖాళీ ఆస్తిని నివేదించండి"/></Link>
        <Link href="/notifications" className="rr-button rr-outline"><Bell size={16} aria-hidden="true"/><LocalText en="Get new rental alerts" te="కొత్త అద్దె అలర్ట్లు పొందండి"/></Link>
      </div>
      <TrustBannerSection />
    </div>
  );
}
