import Link from "next/link";
import { ListingPagination } from "@/components/ListingPagination";
import { LocalText } from "@/components/LocalText";
import { Suspense } from "react";
import { AlertCircle, Home } from "lucide-react";
import { HomeBanner } from "@/components/HomeBanner";
import { PropertyCard } from "@/components/PropertyCard";
import { SearchFilters } from "@/components/SearchFilters";
import { TrustBannerSection } from "@/components/TrustBannerSection";
import { fetchPropertiesSSR, searchFilterKey } from "@/lib/api";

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
    <div>
      <HomeBanner totalListings={totals?.total} verifiedListings={totals?.verified_total} />

      <div className="mt-3 sm:-mt-8 sm:px-4">
        <Suspense
          fallback={
            <div className="h-32 animate-pulse rounded-2xl bg-stone-200" />
          }
        >
          <SearchFilters key={searchFilterKey(sp)} />
        </Suspense>
      </div>

      <div className="mt-3 flex flex-wrap gap-2"><Link href="/assistant" className="inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 text-sm font-semibold text-white"><LocalText en="Ask AI assistant" te="AI సహాయకుడిని అడగండి"/></Link><Link href="/discover" className="inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 text-sm font-semibold text-white"><LocalText en="Smart search & map" te="స్మార్ట్ శోధన మరియు మ్యాప్"/></Link><Link href="/reports" className="inline-flex min-h-11 items-center rounded-xl border bg-white px-4 text-sm font-semibold text-emerald-800"><LocalText en="Report a vacancy" te="ఖాళీ ఆస్తిని నివేదించండి"/></Link><Link href="/notifications" className="inline-flex min-h-11 items-center rounded-xl border bg-white px-4 text-sm font-semibold text-emerald-800"><LocalText en="Get new rental alerts" te="కొత్త అద్దె అలర్ట్లు పొందండి"/></Link></div>
      {invalidFilters && <div role="alert" className="mt-4 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900"><LocalText en="Invalid search filters. Reset and try again." te="శోధన ఎంపికలు చెల్లవు. రీసెట్ చేసి మళ్లీ ప్రయత్నించండి."/></div>}
      {apiOffline && (
        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Listings are temporarily unavailable</p>
            <p className="mt-0.5 text-xs text-amber-800">
              Please try again shortly.
            </p>
          </div>
        </div>
      )}

      <nav aria-label="Rental availability" className="mt-5 flex flex-wrap gap-2">
        {[0,7,15,30,60].map(days=>{
          const query=new URLSearchParams();
          for(const [key,value] of Object.entries(sp)) if(key!=="page"&&key!=="upcoming_days") for(const item of Array.isArray(value)?value:value?[value]:[]) query.append(key,item);
          if(days) query.set("upcoming_days",String(days));
          const active=days?String(sp.upcoming_days)===String(days):!upcoming;
          return <Link key={days} href={query.size?"/?"+query.toString()+"#listings-grid":"/#listings-grid"} aria-current={active?"page":undefined} className={"min-h-11 inline-flex items-center rounded-xl border px-3 text-sm font-semibold "+(active?"bg-emerald-800 text-white":"bg-white text-emerald-800")}>{days?<LocalText en={days+" days"} te={days+" రోజులు"}/>:<LocalText en="Available now" te="ఇప్పుడు అందుబాటులో"/>}</Link>;
        })}
        <Link href={"/discover"+(upcoming?"?upcoming_days="+encodeURIComponent(String(sp.upcoming_days)):"")} className="inline-flex min-h-11 items-center rounded-xl border bg-white px-3 text-sm font-semibold text-emerald-800"><LocalText en="Map view" te="మ్యాప్ వీక్షణ"/></Link>
      </nav>
      <section id="listings-grid" className="mt-7 scroll-mt-24 sm:mt-12">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
              <LocalText en={upcoming?"Upcoming vacancies":"Live To-Let Radar"} te={upcoming?"త్వరలో అందుబాటులోకి వచ్చే ఇళ్లు":"లైవ్ టు-లెట్ రాడార్"} />
            </h2>
            <p className="text-xs text-slate-500">
              <LocalText en={upcoming?"Expected dates only — owner must confirm when vacant":"Owner-confirmed availability · Field inspection shown separately"} te={upcoming?"అంచనా తేదీలు మాత్రమే — ఖాళీ అయినప్పుడు యజమాని నిర్ధారించాలి":"యజమాని నిర్ధారించిన అందుబాటు · ఫీల్డ్ తనిఖీ వేరు"} />
            </p>
          </div>
          {!apiOffline && !invalidFilters && <span role="status" className="rounded-full bg-stone-200/70 px-3 py-1 text-xs font-bold text-slate-700">
            {data.total} <LocalText en={data.total === 1 ? "property" : "properties"} te="ఆస్తులు" />
          </span>}
        </div>

        {data.items.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:gap-7">
            {data.items.map((property) => (
              <PropertyCard key={property.id} property={property} />
            ))}
          </div>
        ) : !apiOffline && !invalidFilters ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-6 sm:p-12 text-center shadow-sm">
            <Home className="mx-auto h-10 w-10 text-slate-400" />
            <h3 className="mt-3 text-base font-bold text-slate-900">
              No matching rental properties found
            </h3>
            <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
              Try resetting your search filters to explore more homes and shops in
              Rayachoti.
            </p>
          </div>
        ) : null}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
          <p className="text-sm font-medium text-emerald-950"><LocalText en="Can't find the rental you need? Let local owners respond to your requirements." te="మీకు కావాల్సిన అద్దె దొరకలేదా? మీ అవసరాలకు స్థానిక యజమానులు స్పందించే అవకాశం ఇవ్వండి." /></p>
          <Link href="/requirements" className="inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white"><LocalText en="I need a rental" te="అద్దె ఇల్లు కావాలి" /></Link>
        </div>
        <ListingPagination page={data.page} totalPages={data.total_pages} path="/" query={sp} />
      </section>

      <TrustBannerSection />
    </div>
  );
}
