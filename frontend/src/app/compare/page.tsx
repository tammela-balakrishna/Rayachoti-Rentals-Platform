"use client";
import { AvailabilityLabel } from "@/components/AvailabilityLabel";

import Link from "next/link";
import { Home, Columns2, X, RefreshCw } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useAppContext } from "@/components/LanguageProvider";
import { useDiscovery } from "@/components/PropertyDiscoveryProvider";
import { SavePropertyButton } from "@/components/PropertyActions";
import { clientApiFetch } from "@/lib/api";
import { AMENITY_KEYS, formatINR, rentalTypeLabel } from "@/lib/rayachoti";
import type { PropertySummary } from "@/lib/types";

type Entry = {property_id: string; property: PropertySummary | null};
const outline = "inline-flex min-h-11 items-center justify-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-emerald-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
const primary = "inline-flex min-h-11 items-center justify-center rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 focus-visible:ring-2 focus-visible:ring-emerald-600";

export default function ComparePage() {
  const { lang } = useAppContext();
  const { comparisonIds, compareReady, toggleCompare, clearCompare } = useDiscovery();
  const [revision,setRevision] = useState(0);
  const key = comparisonIds.join(",");
  const [result,setResult] = useState<{key:string;revision:number;items:Entry[]|null;failed:boolean}|null>(null);
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  useEffect(()=>{
    if (!compareReady || !key) return;
    const controller=new AbortController();
    const query=new URLSearchParams();
    key.split(",").forEach(id=>query.append("property_id",id));
    clientApiFetch<Entry[]>("/api/v1/property-comparison?"+query,{cache:"no-store",signal:controller.signal})
      .then(items=>{if(!controller.signal.aborted)setResult({key,revision,items,failed:false});})
      .catch(()=>{if(!controller.signal.aborted)setResult({key,revision,items:null,failed:true});});
    return ()=>controller.abort();
  },[key,compareReady,revision]);
  const current=result?.key===key && result.revision===revision ? result : null;
  const items=current?.items;
  const props=items?.flatMap(entry=>entry.property?[entry.property]:[])??[];
  const costs=props.flatMap(p=>p.security_deposit===null?[]:[p.rent_amount+p.security_deposit]);
  const minCost=costs.length>1?Math.min(...costs):null;
  const yes=tr("Yes","ఉంది"),no=tr("No","లేదు"),unknown=tr("Not specified","తెలియదు");
  const furnish=(p:PropertySummary)=>p.furnishing===null?unknown:lang==="en"?p.furnishing:({"Unfurnished":"ఖాళీ ఇల్లు","Semi-Furnished":"కొంత ఫర్నిచర్","Fully Furnished":"పూర్తి ఫర్నిచర్"}[p.furnishing]);
  const target=(p:PropertySummary)=>p.target_tenant===null?unknown:lang==="en"?p.target_tenant:({Any:"ఎవరైనా",Family:"కుటుంబం",Bachelors:"అవివాహితులు",Students:"విద్యార్థులు"}[p.target_tenant]);
  const rows:{label:string;value:(p:PropertySummary)=>ReactNode}[]=[
    {label:tr("Availability","అందుబాటు"),value:p=><AvailabilityLabel property={p}/>},
    {label:tr("Monthly rent","నెల అద్దె"),value:p=><strong className="text-emerald-800">{formatINR(p.rent_amount)}</strong>},
    {label:tr("Security deposit","డిపాజిట్"),value:p=>p.security_deposit===null?unknown:formatINR(p.security_deposit)},
    {label:tr("First month + deposit","మొదటి నెల అద్దె + డిపాజిట్"),value:p=>p.security_deposit===null?unknown:<div className="font-bold">{formatINR(p.rent_amount+p.security_deposit)}{minCost===p.rent_amount+p.security_deposit&&<span className="mt-1 block text-xs font-semibold text-emerald-700">{tr("Lowest among selected","ఎంచుకున్న వాటిలో తక్కువ")}</span>}</div>},
    {label:tr("Property type","ఆస్తి రకం"),value:p=>rentalTypeLabel(p.bhk_type,lang)},
    {label:tr("Locality","ప్రాంతం"),value:p=>p.neighborhood},
    {label:tr("Landmark","గుర్తింపు స్థలం"),value:p=>p.landmark||unknown},
    {label:tr("Furnishing","ఫర్నిచర్"),value:furnish},
    {label:tr("Preferred tenants","ఇష్టపడే అద్దెదారులు"),value:target},
    {label:tr("Field verified","ఫీల్డ్ ధృవీకరణ"),value:p=>p.is_verified?yes:tr("Not verified","ధృవీకరించలేదు")},
    ...AMENITY_KEYS.map(a=>({label:lang==="te"?a.labelTe:a.labelEn,value:(p:PropertySummary)=>p.amenities?.[a.key]===true?yes:p.amenities?.[a.key]===false?no:unknown})),
  ];
  return <section className="mx-auto max-w-6xl space-y-5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">{tr("Compare properties","ఆస్తులను పోల్చండి")}</h1>
        <p className="mt-1 text-sm text-slate-600">{tr("Compare up to 3 rentals side by side, using current listing details.","ప్రస్తుత వివరాలతో మూడు అద్దె ఆస్తులను పక్కపక్కన పోల్చండి.")}</p></div>
      <div className="flex flex-wrap gap-2"><Link href="/" className={outline}>{tr("Browse rentals","అద్దె ఆస్తులు")}</Link>{comparisonIds.length>0&&<button type="button" onClick={clearCompare} className={outline}>{tr("Clear comparison","పోలిక తొలగించండి")}</button>}</div>
    </div>
    {!compareReady ? <p role="status">{tr("Loading…","లోడ్ అవుతోంది…")}</p> : comparisonIds.length===0 ? <div className="rounded-3xl border border-dashed bg-white p-8 text-center"><Columns2 className="mx-auto h-10 w-10 text-emerald-700" aria-hidden="true"/><h2 className="mt-3 text-lg font-bold">{tr("Choose rentals to compare","పోల్చడానికి ఆస్తులను ఎంచుకోండి")}</h2><p className="my-3 text-sm text-slate-600">{tr("Use the Compare button on any public listing.","ప్రకటనలో పోల్చండి బటన్ ఉపయోగించండి.")}</p><Link href="/" className={primary}>{tr("Browse rentals","అద్దె ఆస్తులు చూడండి")}</Link></div> :
    <>
      <div className="flex flex-wrap items-center justify-between gap-2"><p role="status" className="text-sm text-slate-600">{comparisonIds.length} / 3 {tr("selected","ఎంచుకున్నారు")}{comparisonIds.length===1&&tr(" · Add another property to compare."," · ఇంకొక ఆస్తిని ఎంచుకోండి.")}</p><button type="button" onClick={()=>setRevision(v=>v+1)} className={outline}><RefreshCw className="h-4 w-4" aria-hidden="true"/>{tr("Refresh","రిఫ్రెష్")}</button></div>
      {current?.failed?<p role="alert" className="rounded-xl bg-red-50 p-4 text-red-800">{tr("Could not load comparison. Refresh to retry.","పోలిక లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి.")}</p>:!items?<p role="status" className="rounded-xl bg-white p-5">{tr("Loading property details…","ఆస్తి వివరాలు లోడ్ అవుతున్నాయి…")}</p>:
      <>
        <p className="text-xs text-slate-500 sm:hidden">{tr("Scroll the table sideways to see all selected rentals.","అన్ని ఆస్తులను చూడడానికి పట్టికను పక్కకు స్క్రోల్ చేయండి.")}</p>
        <div role="region" aria-label={tr("Property comparison table, scroll horizontally","ఆస్తుల పోలిక పట్టిక")} tabIndex={0} className="max-w-full overflow-x-auto rounded-2xl border bg-white focus-visible:ring-2 focus-visible:ring-emerald-600">
          <table className="w-full table-fixed border-collapse text-left text-sm" style={{minWidth:120+items.length*150}}>
            <caption className="sr-only">{tr("Comparison of the selected rental properties","ఎంచుకున్న అద్దె ఆస్తుల పోలిక")}</caption>
            <thead><tr className="align-top"><th scope="col" className="sticky left-0 z-10 w-[120px] border-b border-r bg-slate-50 p-3 align-middle font-bold sm:w-44">{tr("Details","వివరాలు")}</th>
              {items.map((entry,i)=><th key={entry.property_id} scope="col" className="border-b border-r p-2 align-top sm:p-4">
                <div className="mb-2 flex items-center justify-between gap-1"><span className="text-xs text-slate-500">{tr("Property","ఆస్తి")} {i+1}</span><button type="button" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border text-slate-600 hover:bg-red-50" aria-label={tr("Remove property","ఆస్తిని తొలగించండి")+" "+(i+1)} onClick={()=>toggleCompare(entry.property_id)}><X className="h-4 w-4" aria-hidden="true"/></button></div>
                {entry.property?<><Link href={"/properties/"+entry.property.slug} className="block aspect-[4/3] overflow-hidden rounded-xl bg-slate-100">{entry.property.images[0]?<img src={entry.property.images[0]} alt={entry.property.title} className="h-full w-full object-cover"/>:<div className="flex h-full items-center justify-center"><Home className="h-8 w-8 text-emerald-700" aria-hidden="true"/></div>}</Link><Link href={"/properties/"+entry.property.slug} className="mt-2 block break-words text-sm font-bold text-emerald-900 underline decoration-emerald-200">{entry.property.title}</Link><div className="mt-2"><SavePropertyButton id={entry.property_id} slug={entry.property.slug}/></div></>:<p className="break-words text-slate-600">{tr("Property unavailable","ఆస్తి అందుబాటులో లేదు")}</p>}
              </th>)}
            </tr></thead>
            <tbody>{rows.map((r,i)=><tr key={r.label} className={i%2?"bg-slate-50":"bg-white"}><th scope="row" className="sticky left-0 z-10 break-words border-b border-r bg-slate-50 p-3 text-xs font-semibold text-slate-700 sm:text-sm">{r.label}</th>{items.map(e=><td key={e.property_id} className="break-words border-b border-r p-3 align-top">{e.property?r.value(e.property):"—"}</td>)}</tr>)}</tbody>
          </table>
        </div>
        <p className="text-xs text-slate-600">{tr("First month + deposit includes only the listed rent and security deposit. Confirm any other costs with the owner.","మొదటి నెల అద్దె + డిపాజిట్‌లో ప్రకటించిన అద్దె, డిపాజిట్ మాత్రమే ఉన్నాయి. ఇతర ఖర్చులు యజమానిని అడగండి.")}</p>
        {comparisonIds.length<3&&<Link href="/" className={primary}>{tr("Add another property","ఇంకొక ఆస్తిని ఎంచుకోండి")}</Link>}
      </>}
    </>}
  </section>;
}

