"use client";
import {useEffect,useState} from "react";
import Link from "next/link";
import {Home} from "lucide-react";
import {clientApiFetch} from "@/lib/api";
import {LocalText} from "@/components/LocalText";
type RentalReference={id:string;source_platform:string;source_url:string;locality:string;configuration:string;property_type:string|null;area_sqft:number|null;monthly_rent_inr:number;deposit_inr:number|null;deposit_approximate:boolean;furnishing:string|null;bathrooms:number|null;representative_image_url:string|null};
export default function ExternalListings(){
 const [rows,setRows]=useState<RentalReference[]|null>(null),[error,setError]=useState(false);
 useEffect(()=>{const c=new AbortController();clientApiFetch<{items:RentalReference[]}>("/api/v1/external-listings",{signal:c.signal}).then(x=>{if(!c.signal.aborted)setRows(x.items)}).catch(()=>{if(!c.signal.aborted)setError(true)});return()=>c.abort()},[]);
 return <main className="mx-auto max-w-6xl space-y-5 px-4 py-6">
 <header><h1 className="text-2xl font-bold sm:text-3xl"><LocalText en="Externally sourced rental references" te="ఇతర వేదికల అద్దె సమాచారం"/></h1><p className="mt-2 text-sm text-slate-600"><LocalText en="Collected listings managed by Rayachoti Rentals. Prices are reported asking rents; ownership and availability are not confirmed. Illustrative photos are not actual property photographs." te="రాయచోటి రెంటల్స్ సేకరించిన సమాచారం. ధరలు ప్రకటించిన అద్దెలు; యాజమాన్యం, అందుబాటు నిర్ధారించలేదు. నమూనా చిత్రాలు అసలు ఆస్తి చిత్రాలు కావు."/></p></header>
 <div className="flex gap-3 flex-wrap"><Link href="/" className="rr-button rr-outline"><LocalText en="Live rental listings" te="ప్రస్తుత అద్దె ఆస్తులు"/></Link><Link href="/dashboard" className="rr-button rr-primary"><LocalText en="List your own property" te="మీ ఆస్తిని నమోదు చేయండి"/></Link></div>
 {error?<p role="alert">Unable to load rental references.</p>:!rows?<p role="status">Loading references…</p>:rows.length===0?<p className="rounded-xl border p-5 text-slate-600">No published rental references yet.</p>:<div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{rows.map(row=><article key={row.id} className="overflow-hidden rounded-xl border bg-white">
 {row.representative_image_url?<div className="relative"><img src={row.representative_image_url} alt="Illustrative property image, not actual rental" referrerPolicy="no-referrer" loading="lazy" className="aspect-[4/3] w-full object-cover"/><span className="absolute bottom-2 left-2 rounded bg-white px-2 py-1 text-xs font-semibold">Representative image</span></div>:<div className="grid aspect-[4/3] place-items-center bg-slate-100 text-slate-500"><div className="text-center"><Home className="mx-auto mb-2"/><p className="text-sm">Photo not available</p></div></div>}
 <div className="space-y-2 p-4"><span className="inline-block rounded bg-amber-50 px-2 py-1 text-xs font-medium text-amber-900">Availability unconfirmed</span><h2 className="font-bold">{row.configuration} {row.property_type??""}</h2><p className="text-sm text-slate-600">{row.locality}, Rayachoti</p><p className="text-xl font-bold">₹{row.monthly_rent_inr.toLocaleString("en-IN")}<span className="text-sm font-normal"> / month</span></p><p className="text-sm">Area: {row.area_sqft===null?"Not specified":row.area_sqft+" sq.ft"} · Deposit: {row.deposit_inr===null?"Not specified":(row.deposit_approximate?"Approx. ":"")+"₹"+row.deposit_inr.toLocaleString("en-IN")}</p><p className="text-sm">Furnishing: {row.furnishing??"Not specified"}</p><p className="text-xs text-slate-600">Source: {row.source_platform} · Admin-managed, not verified</p><a href={row.source_url} target="_blank" rel="noopener noreferrer" className="rr-button rr-outline w-full">View original listing</a></div>
 </article>)}</div>}
 </main>
}
