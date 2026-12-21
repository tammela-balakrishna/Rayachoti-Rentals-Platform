"use client";

import Link from "next/link";
import { Heart, Columns2, Check, ArrowRight, Share2 } from "lucide-react";
import { useState } from "react";
import { useAuth } from "./AuthProvider";
import { useAppContext } from "./LanguageProvider";
import { MAX_COMPARE, useDiscovery } from "./PropertyDiscoveryProvider";

const button = "inline-flex min-h-11 min-w-0 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-emerald-50 focus-visible:ring-2 focus-visible:ring-emerald-600 disabled:opacity-50";
const selected = " border-emerald-500 bg-emerald-50 text-emerald-800";

export function SavePropertyButton({ id, slug, removable = false }: { id: string; slug?: string; removable?: boolean }) {
  const { user, loading } = useAuth();
  const { lang } = useAppContext();
  const { savedIds, savedReady, savedFailed, saving, setSaved, refreshSaved } = useDiscovery();
  const [error, setError] = useState("");
  const te = lang === "te";
  const saved = savedIds.includes(id);
  const label = saved || removable ? (te ? "తీసివేయండి" : "Remove saved") : (te ? "సేవ్ చేయండి" : "Save");
  if (loading) return null;
  if (!user) return slug ? <Link href={"/login?next=" + encodeURIComponent("/properties/" + slug)} className={button}><Heart className="h-4 w-4" aria-hidden="true"/>{te ? "సేవ్ చేయండి" : "Save"}</Link> : null;
  if (user.role !== "tenant") return null;
  return <div className="min-w-0">
    <button type="button" className={button + (saved ? selected : "")} disabled={saving || (!savedReady && !savedFailed)} aria-pressed={saved} onClick={async()=>{
      setError("");
      if (savedFailed) { refreshSaved(); return; }
      try { await setSaved(id, !saved && !removable); }
      catch (err) { setError(err instanceof Error && err.message.includes("up to 100") ? "limit" : "failed"); }
    }}>
      <Heart className={"h-4 w-4 shrink-0" + (saved ? " fill-current" : "")} aria-hidden="true"/>
      {savedFailed ? (te ? "మళ్లీ ప్రయత్నించండి" : "Retry saved") : label}
    </button>
    {error && <p className="mt-1 max-w-64 text-xs text-red-700" role="alert">{error === "limit" ? (te ? "100 వరకు సేవ్ చేయవచ్చు. ఒకటి తీసివేయండి." : "Shortlist full (100). Remove one first.") : (te ? "మార్పు సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not update saved properties. Try again.")}</p>}
  </div>;
}

export function ComparePropertyButton({ id }: { id: string }) {
  const { lang } = useAppContext();
  const { comparisonIds, compareReady, toggleCompare } = useDiscovery();
  const te = lang === "te";
  const active = comparisonIds.includes(id);
  const full = !active && comparisonIds.length >= MAX_COMPARE;
  return <button type="button" className={button + (active ? selected : "")} aria-pressed={active}
    disabled={!compareReady || full} onClick={()=>toggleCompare(id)}>
    {active ? <Check className="h-4 w-4 shrink-0" aria-hidden="true"/> : <Columns2 className="h-4 w-4 shrink-0" aria-hidden="true"/>}
    {active ? (te ? "పోలికలో ఉంది" : "Added to compare") : full ? (te ? "3 ఎంచుకున్నారు" : "Compare full (3)") : (te ? "పోల్చండి" : "Compare")}
  </button>;
}

export function PropertyActions({ id, slug, share = false }: { id: string; slug: string; share?:boolean }) {
  const { lang } = useAppContext();
  const { comparisonIds } = useDiscovery();
  return <div className="flex flex-wrap items-start gap-2">
    <SavePropertyButton id={id} slug={slug}/>
    <ComparePropertyButton id={id}/>
    {share&&<a className={button} href={"https://wa.me/?text="+encodeURIComponent("https://rcthomerentals.balatech.tech/properties/"+slug)} target="_blank" rel="noopener noreferrer"><Share2 size={16} aria-hidden="true"/>{lang==="te"?"వాట్సాప్‌లో పంపండి":"Share on WhatsApp"}</a>}
    {comparisonIds.includes(id) && <Link href="/compare" className={button + selected}>
      {lang === "te" ? "పోలిక చూడండి" : "View comparison"} ({comparisonIds.length})<ArrowRight className="h-4 w-4" aria-hidden="true"/>
    </Link>}
  </div>;
}
