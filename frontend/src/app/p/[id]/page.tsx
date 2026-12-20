"use client";
import Link from "next/link";
import {useEffect,useState,useRef} from "react";
import {useParams} from "next/navigation";
import {useAppContext} from "@/components/LanguageProvider";
import {getApiBaseUrl} from "@/lib/api";
type Status={state:string;title:string|null;neighborhood:string|null;property_path:string|null;available_from:string|null};
export default function QRLanding(){
 const {id}=useParams<{id:string}>();const {lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;
 const [status,setStatus]=useState<Status|null>(null),[error,setError]=useState("");const counted=useRef("");
 useEffect(()=>{const ctrl=new AbortController();fetch(getApiBaseUrl()+"/api/v1/market/qr/"+encodeURIComponent(id),{cache:"no-store",signal:ctrl.signal}).then(async r=>{if(!r.ok)throw Error();const data=await r.json();if(ctrl.signal.aborted)return;setStatus(data);if(counted.current!==id){counted.current=id;void fetch(getApiBaseUrl()+"/api/v1/market/qr/"+encodeURIComponent(id)+"/scan",{method:"POST"}).catch(()=>{});}}).catch(()=>{if(!ctrl.signal.aborted)setError("Could not load property status.");});return()=>ctrl.abort();},[id]);
 const states:Record<string,string>={available_now:t("Available now","ఇప్పుడు అందుబాటులో ఉంది"),upcoming:t("Upcoming vacancy","త్వరలో ఖాళీ"),rented:t("Currently rented","ప్రస్తుతం అద్దెకు ఇచ్చారు"),confirmation_pending:t("Awaiting owner confirmation","యజమాని నిర్ధారణ కోసం వేచి ఉంది"),unavailable:t("Currently unavailable","ప్రస్తుతం అందుబాటులో లేదు")};
 return <section className="mx-auto max-w-lg space-y-5 rounded-3xl border bg-white p-6 text-center"><h1 className="text-2xl font-extrabold text-emerald-900">Rayachoti Rentals</h1>{error?<p role="alert">{t(error,"ఆస్తి స్థితి లోడ్ కాలేదు.")}</p>:!status?<p role="status">{t("Checking availability…","అందుబాటు తనిఖీ…")}</p>:<><h2 className="text-xl font-bold">{states[status.state]||states.unavailable}</h2>{status.title&&<p>{status.title} · {status.neighborhood}</p>}{status.available_from&&status.state==="upcoming"&&<p>{t("Expected from","అంచనా తేదీ")} {status.available_from}</p>}{status.property_path&&<Link href={status.property_path} className="inline-flex rounded-xl bg-emerald-700 px-4 py-3 font-semibold text-white">{t("View rental","ఆస్తి చూడండి")}</Link>}</>}<p><Link href="/" className="text-emerald-800 underline">{t("Browse rentals","అద్దె ఇళ్లు చూడండి")}</Link></p><p className="text-xs text-slate-500">Bala Tech IT Solutions</p></section>;
}
