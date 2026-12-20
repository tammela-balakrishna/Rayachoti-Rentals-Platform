"use client";
import Link from "next/link";
import {useEffect,useState} from "react";
import {useAppContext} from "./LanguageProvider";
import {clientApiFetch} from "@/lib/api";
import {formatINR} from "@/lib/rayachoti";
import type {PropertySummary} from "@/lib/types";
const KEY="rr_recent_public";
type Recent={id:string;title:string};
function read():Recent[]{try{const value=JSON.parse(sessionStorage.getItem(KEY)||"[]");return Array.isArray(value)?value.filter((x:Recent)=>typeof x.id==="string"&&/^[a-zA-Z0-9-]+$/.test(x.id)&&typeof x.title==="string").slice(0,6):[];}catch{return [];}}
export function recordRecent(id:string,title:string){try{sessionStorage.setItem(KEY,JSON.stringify([{id,title:title.slice(0,180)},...read().filter(x=>x.id!==id)].slice(0,6)));}catch{/* optional browser history */}}
export function RecentlyViewed(){const{lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;const [items,setItems]=useState<PropertySummary[]>([]);
useEffect(()=>{const c=new AbortController();void Promise.all(read().map(x=>clientApiFetch<PropertySummary>("/api/v1/properties/"+x.id+"?track_view=false",{signal:c.signal,cache:"no-store"}).catch(()=>null))).then(data=>{if(!c.signal.aborted)setItems(data.filter((v):v is PropertySummary=>!!v));});return()=>c.abort();},[]);
if(!items.length)return null;return <section className="rounded-2xl border bg-white p-4 space-y-3"><div className="flex flex-wrap justify-between gap-2"><h2 className="text-lg font-bold">{t("Recently viewed in this tab","ఇటీవల చూసిన ఆస్తులు")}</h2><button type="button" className="underline text-sm" onClick={()=>{try{sessionStorage.removeItem(KEY);}catch{}setItems([]);}}>{t("Clear history","చరిత్ర తొలగించండి")}</button></div><div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{items.map(p=><Link key={p.id} href={"/properties/"+p.id} className="block min-w-0 rounded-xl border p-3"><strong className="break-words">{p.title}</strong><p className="text-sm">{p.neighborhood} · {formatINR(p.rent_amount)}</p></Link>)}</div></section>;}
