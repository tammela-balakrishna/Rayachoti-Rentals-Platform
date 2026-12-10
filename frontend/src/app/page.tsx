import { Suspense } from "react";
import { AlertCircle, Home } from "lucide-react";
import { HomeBanner } from "@/components/HomeBanner";
import { PropertyCard } from "@/components/PropertyCard";
import { SearchFilters } from "@/components/SearchFilters";
import { TrustBannerSection } from "@/components/TrustBannerSection";
import { fetchPropertiesSSR } from "@/lib/api";

export default async function HomePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const pick = (key: string): string | undefined => {
    const val = sp[key];
    return Array.isArray(val) ? val[0] : val;
  };

  const { data, apiOffline } = await fetchPropertiesSSR({
    neighborhood: pick("neighborhood"),
    bhk_type: pick("bhk_type"),
    target_tenant: pick("target_tenant"),
    max_rent: pick("max_rent"),
    verified_only: pick("verified_only"),
    q: pick("q"),
    page: pick("page"),
  });

  return (
    <div>
      <HomeBanner totalListings={data.total} />

      <div className="-mt-8 px-1 sm:px-4">
        <Suspense
          fallback={
            <div className="h-32 animate-pulse rounded-2xl bg-stone-200" />
          }
        >
          <SearchFilters />
        </Suspense>
      </div>

      {apiOffline && (
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Backend API not reachable right now</p>
            <p className="mt-0.5 text-xs text-amber-800">
              Start PostgreSQL and FastAPI (
              <code>uvicorn app.main:app --reload --port 8000</code>) to load
              live Rayachoti listings.
            </p>
          </div>
        </div>
      )}

      <section id="listings-grid" className="mt-10 scroll-mt-24">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">
              Available Rentals in Rayachoti
            </h2>
            <p className="text-xs text-slate-500">
              Verified &amp; direct owner homes across Rayachoti — zero brokerage
            </p>
          </div>
          <span className="rounded-full bg-stone-200/70 px-3 py-1 text-xs font-bold text-slate-700">
            {data.total} {data.total === 1 ? "property" : "properties"}
          </span>
        </div>

        {data.items.length > 0 ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((property) => (
              <PropertyCard key={property.id} property={property} />
            ))}
          </div>
        ) : (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-12 text-center shadow-sm">
            <Home className="mx-auto h-10 w-10 text-slate-400" />
            <h3 className="mt-3 text-base font-bold text-slate-900">
              No matching rental properties found
            </h3>
            <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
              Try resetting your search filters to explore more homes and shops in
              Rayachoti.
            </p>
          </div>
        )}
      </section>

      <TrustBannerSection />
    </div>
  );
}
