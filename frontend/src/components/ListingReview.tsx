"use client";
import {useEffect,useState} from "react";
import {useAppContext} from "./LanguageProvider";
import {clientApiFetch} from "@/lib/api";
import {PropertyHistory} from "./PropertyLifecycle";
import { visitInput, visitOutline, visitTime } from "@/lib/visit-ui";

type Item={id:string;title:string;neighborhood:string;state:string;verified:boolean;confirmed_at:string|null;expected_date:string|null;confirmation_expires_at:string|null};
type Page={items:Item[];has_more:boolean};

export function ListingReview(){
  const {user,lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;
  const [scope,setScope]=useState("needs_review"),[offset,setOffset]=useState(0),[data,setData]=useState<Page|null>(null),[error,setError]=useState(false),[reload,setReload]=useState(0);
  useEffect(()=>{if(user?.role!=="admin")return;const c=new AbortController();setData(null);setError(false);
    clientApiFetch<Page>("/api/v1/intelligence/listing-review?scope="+scope+"&offset="+offset,{cache:"no-store",signal:c.signal}).then(r=>{if(!c.signal.aborted)setData(r);}).catch(()=>{if(!c.signal.aborted)setError(true);});
    return()=>c.abort();
  },[user?.id,user?.role,scope,offset,reload]);
  if(user?.role!=="admin")return null;
  const labels:Record<string,string>={available_now:t("Available now","ఇప్పుడు అందుబాటులో ఉంది"),upcoming:t("Upcoming","త్వరలో"),confirmation_pending:t("Confirmation pending","నిర్ధారణ పెండింగ్"),rented:t("Rented","అద్దెకు ఇచ్చారు"),unavailable:t("Unavailable","అందుబాటులో లేదు")};
  return <section className="rounded-2xl border bg-white p-4 space-y-3"><h2 className="font-bold text-lg">{t("Listing freshness and property audit","ప్రకటనల తాజా స్థితి మరియు ఆస్తి చరిత్ర")}</h2><p className="text-sm text-slate-600">{t("Review real availability states. Upcoming properties are not vacant until the owner confirms.","ఆస్తుల వాస్తవ స్థితిని చూడండి. యజమాని నిర్ధారించేవరకు రాబోయే ఆస్తులు ఖాళీగా పరిగణించబడవు.")}</p>
    <div className="flex flex-wrap gap-2 items-end"><label className="flex-1 min-w-0 text-sm font-semibold">{t("Review scope","సమీక్ష పరిధి")}<select className={visitInput} value={scope} onChange={e=>{setScope(e.target.value);setOffset(0)}}><option value="needs_review">{t("Active but not available now","సక్రియంగా ఉన్నా ప్రస్తుతం అందుబాటులో లేనివి")}</option><option value="all">{t("All properties","అన్ని ఆస్తులు")}</option></select></label><button className={visitOutline} onClick={()=>setReload(v=>v+1)}>{t("Refresh listings","ప్రకటనలు రిఫ్రెష్")}</button></div>
    {error?<p role="alert">{t("Could not load listings. Refresh to try again.","ప్రకటనలు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి.")}</p>:!data?<p role="status">{t("Loading listings…","ప్రకటనలు లోడ్ అవుతున్నాయి…")}</p>:data.items.length===0?<p className="text-sm">{t("No listings in this review page.","ఈ పేజీలో ప్రకటనలు లేవు.")}</p>:data.items.map(p=><article key={p.id} className="rounded-xl border p-3"><h3 className="font-semibold break-words">{p.title}</h3><p className="text-sm">{p.neighborhood} · {labels[p.state]||p.state} · {p.verified?t("Field verified","క్షేత్ర ధృవీకరణ"):t("Not field verified","క్షేత్ర ధృవీకరణ లేదు")}</p>{p.confirmed_at&&<p className="text-xs text-slate-600">{t("Last owner confirmation","యజమాని చివరి నిర్ధారణ")}: {visitTime(p.confirmed_at,lang)}</p>}{p.expected_date&&<p className="text-xs text-slate-600">{t("Expected date","అంచనా తేదీ")}: {p.expected_date}</p>}<PropertyHistory id={p.id}/></article>)}
    <div className="flex flex-wrap gap-2"><button className={visitOutline} disabled={offset===0||!data} onClick={()=>setOffset(v=>Math.max(0,v-20))}>{t("Previous","మునుపటి")}</button><button className={visitOutline} disabled={!data?.has_more} onClick={()=>setOffset(v=>v+20)}>{t("Next","తదుపరి")}</button></div>
  </section>;
}
