"use client";
import Link from "next/link";
import {useState} from "react";
import {useAppContext} from "./LanguageProvider";
import {clientApiFetch} from "@/lib/api";
import type {PropertyListResponse,PropertySummary} from "@/lib/types";
import {formatINR} from "@/lib/rayachoti";
import {AvailabilityLabel} from "./AvailabilityLabel";
export function SimilarRentals({id,neighborhood}:{id:string;neighborhood:string}){
 const {lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const [rows,setRows]=useState<PropertySummary[]|null>(null),[busy,setBusy]=useState(false),[failed,setFailed]=useState(false);
 async function load(){if(busy)return;setBusy(true);setFailed(false);try{const response=await clientApiFetch<PropertyListResponse>("/api/v1/properties?"+new URLSearchParams({neighborhood}),{cache:"no-store"});setRows(response.items.filter(p=>p.id!==id&&p.is_active).slice(0,3));}catch{setFailed(true);}finally{setBusy(false)}}
 return <section className="rr-surface p-4 space-y-3"><h2 className="text-lg font-bold">{t("Explore nearby rentals","దగ్గరలోని అద్దె ఆస్తులు")}</h2>
 {rows===null&&!busy&&<button className="rr-button rr-outline" onClick={()=>void load()}>{failed?t("Try again","మళ్లీ ప్రయత్నించండి"):t("Show rentals in this locality","ఈ ప్రాంతంలోని ఆస్తులు చూడండి")}</button>}
 {busy&&<p role="status">{t("Loading…","లోడ్ అవుతోంది…")}</p>}{failed&&<p role="alert" className="rr-error">{t("Nearby rentals are temporarily unavailable.","దగ్గరలోని ఆస్తులు తాత్కాలికంగా అందుబాటులో లేవు.")}</p>}
 {rows?.length===0&&<p>{t("No other matching listings right now.","ప్రస్తుతం ఇతర ఆస్తులు లేవు.")}</p>}{rows?.map(p=><Link key={p.id} href={"/properties/"+p.slug} className="block rounded-xl border p-3"><p className="break-words font-semibold">{p.title}</p><p className="text-sm">{formatINR(p.rent_amount)} / {t("month","నెల")}</p><AvailabilityLabel property={p}/></Link>)}</section>
}
