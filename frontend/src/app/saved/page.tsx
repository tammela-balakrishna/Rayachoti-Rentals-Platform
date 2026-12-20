"use client";

import Link from "next/link";
import { Heart, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { useAppContext } from "@/components/LanguageProvider";
import { useDiscovery } from "@/components/PropertyDiscoveryProvider";
import { RecentlyViewed } from "@/components/RecentlyViewed";
import { PropertyCard } from "@/components/PropertyCard";
import { SavePropertyButton } from "@/components/PropertyActions";
import { clientApiFetch } from "@/lib/api";
import type { PropertySummary } from "@/lib/types";

type SavedItem = { property_id: string; saved_at: string; property: PropertySummary | null };
const link = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 focus-visible:ring-2 focus-visible:ring-emerald-600";

export default function SavedPage() {
  const { user, loading } = useAuth();
  const { lang } = useAppContext();
  const { savedIds, savedReady, savedFailed, refreshSaved, saving } = useDiscovery();
  const [result, setResult] = useState<{ key: string; items: SavedItem[] | null; failed: boolean } | null>(null);
  const owner = user?.role === "tenant" ? user.id : null;
  const key = owner && savedReady ? owner + ":" + savedIds.join(",") : null;
  const tr = (en: string, te: string) => lang === "te" ? te : en;

  useEffect(() => {
    if (!key) { setResult(null); return; }
    if (key.endsWith(":")) { setResult({key,items:[],failed:false}); return; }
    const controller = new AbortController();
    clientApiFetch<SavedItem[]>("/api/v1/saved-properties", {cache:"no-store",signal:controller.signal})
      .then(items=>{if(!controller.signal.aborted)setResult({key,items,failed:false});})
      .catch(()=>{if(!controller.signal.aborted)setResult({key,items:null,failed:true});});
    return ()=>controller.abort();
  },[key]);

  const items = result?.key === key ? result?.items : null;
  const failed = savedFailed || (result?.key === key && result?.failed);
  if (loading) return <p role="status" className="py-10 text-center">{tr("Loading…","లోడ్ అవుతోంది…")}</p>;
  if (!user) return <section className="mx-auto max-w-lg space-y-4 rounded-3xl border bg-white p-6 text-center sm:p-10">
    <Heart className="mx-auto h-10 w-10 text-emerald-700" aria-hidden="true"/>
    <h1 className="text-2xl font-bold">{tr("Saved properties","సేవ్ చేసిన ఆస్తులు")}</h1>
    <p className="text-slate-600">{tr("Sign in as a tenant to keep your shortlist across devices.","మీకు నచ్చిన ఆస్తులను అన్ని పరికరాల్లో చూడటానికి అద్దెదారుగా లాగిన్ చేయండి.")}</p>
    <Link href="/login?next=%2Fsaved" className={link}>{tr("Sign in","లాగిన్ చేయండి")}</Link>
  </section>;
  if (!owner) return <section className="space-y-3 rounded-2xl bg-white p-6">
    <h1 className="text-xl font-bold">{tr("Saved properties","సేవ్ చేసిన ఆస్తులు")}</h1>
    <p>{tr("Saved properties are available to tenant accounts. You can still compare public listings.","అద్దెదారులు మాత్రమే ఆస్తులను సేవ్ చేయగలరు. అందరూ ఆస్తులను పోల్చవచ్చు.")}</p>
    <Link href="/compare" className={link}>{tr("Compare properties","ఆస్తులను పోల్చండి")}</Link>
  </section>;
  return <section className="space-y-5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">{tr("Saved properties","సేవ్ చేసిన ఆస్తులు")}</h1>
      <p className="mt-1 text-sm text-slate-600">{tr("Your private shortlist. Prices and availability are checked when you open this page.","మీ వ్యక్తిగత జాబితా. ఈ పేజీ తెరిచినప్పుడు ధరలు, లభ్యత తనిఖీ చేస్తాము.")}</p>
      {savedReady && <p className="mt-2 text-sm font-semibold text-emerald-800">{savedIds.length} / 100 {tr("saved","సేవ్ చేశారు")}</p>}</div>
      <button type="button" disabled={saving} onClick={()=>{setResult(null);refreshSaved();}} className="inline-flex min-h-11 items-center gap-2 rounded-xl border bg-white px-3 py-2 text-sm font-semibold text-slate-700"><RefreshCw className="h-4 w-4" aria-hidden="true"/>{tr("Refresh","రిఫ్రెష్")}</button>
    </div>
    <RecentlyViewed/>
    <Link className={link} href="/visit-plan">{tr("Plan property visits","ఆస్తుల సందర్శన ప్రణాళిక")}</Link>
    {failed ? <div role="alert" className="rounded-xl bg-red-50 p-4 text-red-900">{tr("Could not load saved properties. Refresh to retry.","సేవ్ చేసిన ఆస్తులు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి.")}</div> :
      !items ? <p role="status" className="rounded-2xl bg-white p-5 text-slate-600">{tr("Loading saved properties…","ఆస్తులు లోడ్ అవుతున్నాయి…")}</p> :
      items.length===0 ? <div className="rounded-3xl border border-dashed bg-white p-6 text-center sm:p-10"><Heart className="mx-auto h-10 w-10 text-emerald-700" aria-hidden="true"/><h2 className="mt-3 text-lg font-bold">{tr("Your shortlist is empty","మీ జాబితా ఖాళీగా ఉంది")}</h2><p className="my-3 text-sm text-slate-600">{tr("Save properties while browsing to find them here.","ఆస్తులను వెతికేటప్పుడు సేవ్ చేస్తే అవి ఇక్కడ కనిపిస్తాయి.")}</p><Link className={link} href="/">{tr("Browse rentals","అద్దె ఆస్తులు చూడండి")}</Link></div> :
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{items.map(item=>item.property?
        <PropertyCard key={item.property_id} property={item.property}/>:
        <article key={item.property_id} className="space-y-3 rounded-2xl border bg-white p-5"><h2 className="font-bold text-slate-800">{tr("Property unavailable","ఆస్తి అందుబాటులో లేదు")}</h2><p className="text-sm text-slate-600">{tr("This listing is no longer public. You can remove it from your shortlist.","ఈ ప్రకటన అందుబాటులో లేదు. మీ జాబితా నుండి తీసివేయవచ్చు.")}</p><SavePropertyButton id={item.property_id} removable/></article>)}</div>}
    {items && items.length > 0 && <Link href="/" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">{tr("Browse more rentals","మరిన్ని అద్దె ఆస్తులు చూడండి")}</Link>}
  </section>;
}
