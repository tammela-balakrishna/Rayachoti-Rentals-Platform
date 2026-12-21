import { ListingPagination } from "@/components/ListingPagination";
import { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {notFound} from "next/navigation";
import {LocalText} from "@/components/LocalText";
import { ArrowLeft, MapPin } from "lucide-react";
import { PropertyCard } from "@/components/PropertyCard";
import { SearchFilters } from "@/components/SearchFilters";
import { fetchPropertiesSSR, searchFilterKey } from "@/lib/api";
import { findNeighborhoodBySlug } from "@/lib/rayachoti";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ neighborhood: string }>;
}): Promise<Metadata> {
  const { neighborhood: slug } = await params;
  const locality = findNeighborhoodBySlug(slug);
  if(!locality)return {title:"Locality not found",robots:{index:false,follow:false}};
  const label=locality.nameEn;

  return {
    alternates:{canonical:"/rentals/rayachoti/"+locality.slug},
    title: `Houses & Shops for Rent in ${label}, Rayachoti`,
    description: `Browse verified 1BHK, 2BHK, 3BHK houses and commercial shops for rent in ${label}, Rayachoti (Annamayya District) with zero brokerage.`,
  };
}

export default async function NeighborhoodSeoPage({
  params,
  searchParams,
}: {
  params: Promise<{ neighborhood: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { neighborhood: slug } = await params;
  const sp = await searchParams;
  const locality = findNeighborhoodBySlug(slug);
  if(!locality)notFound();
  const localityName = locality.nameEn;

  const { data, apiOffline, invalidFilters } = await fetchPropertiesSSR({ ...sp, neighborhood: localityName });

  return (
    <div className="space-y-6">
      <div className="rounded-3xl bg-gradient-to-r from-brand-900 to-brand-700 p-4 text-white shadow-md sm:p-12">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-white transition hover:bg-white/25"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> <LocalText en="All Rayachoti Areas" te="అన్ని రాయచోటి ప్రాంతాలు"/>
        </Link>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 text-saffron-400">
            <MapPin className="h-6 w-6" />
          </span>
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-4xl">
              <LocalText en={`Rentals in ${localityName}, Rayachoti`} te={`రాయచోటి, ${locality.nameTe}లో అద్దె ఆస్తులు`}/>
            </h1>
            {locality && (
              <p className="mt-1 text-sm text-brand-100">
                {locality.nameTe} • {locality.zone} • Landmarks:{" "}
                {locality.landmarks.join(", ")}
              </p>
            )}
          </div>
        </div>
      </div>

      <Suspense
        fallback={
          <div className="h-24 animate-pulse rounded-2xl bg-stone-200" />
        }
      >
        <SearchFilters key={searchFilterKey(sp)} fixedNeighborhood={localityName} />
      </Suspense>

      {invalidFilters ? <div role="alert" className="rounded-2xl bg-amber-50 p-4 text-sm text-amber-900">Invalid search filters. Reset and try again.</div> : apiOffline ? <div role="alert" className="rounded-2xl bg-amber-50 p-4 text-sm text-amber-900">Listings are temporarily unavailable. Try again shortly.</div> : data.items.length > 0 ? (
        <div id="listings-grid" className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((property) => (
            <PropertyCard key={property.id} property={property} />
          ))}
        </div>
      ) : (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-600">
          No active listings found in {localityName} right now.
        </div>
      )}
      <ListingPagination page={data.page} totalPages={data.total_pages} path={`/rentals/rayachoti/${slug}`} query={sp} />
    </div>
  );
}
