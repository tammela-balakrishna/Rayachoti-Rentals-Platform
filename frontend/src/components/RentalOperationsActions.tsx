"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useAppContext } from "./LanguageProvider";
import { rentalStatus, rentalError } from "@/lib/rental-operations-i18n";
import { clientApiFetch } from "@/lib/api";

type Review={id:string;rating:number;comment:string};
export function RentalOperationsActions({id}:{id:string}){
 const {user,lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;
 const [report,setReport]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[success,setSuccess]=useState(""),[reviews,setReviews]=useState<Review[]>([]);
 const [chatReady,setChatReady]=useState(false);
 useEffect(()=>{const c=new AbortController();clientApiFetch<{items:Review[]}>("/api/v1/rental-operations/properties/"+id+"/reviews",{signal:c.signal}).then(r=>{if(!c.signal.aborted)setReviews(r.items)}).catch(()=>{});return()=>c.abort()},[id]);
 useEffect(()=>{setReport(false);setError("");setSuccess("");setChatReady(false)},[id,user?.id]);
 async function action(path:string,data:object){setBusy(true);setError("");try{await clientApiFetch("/api/v1/rental-operations"+path,{method:"POST",body:JSON.stringify(data)});return true}catch(e){setError(rentalError(e,lang));return false}finally{setBusy(false)}}
 return <section className="rr-surface space-y-3 p-4">
  <h2 className="font-bold">{t("Rental tools","అద్దె సాధనాలు")}</h2>
  {user?.role==="tenant"&&<button className="rr-button rr-primary w-full" disabled={busy} onClick={async()=>{if(await action("/conversations",{property_id:id}))setChatReady(true)}}>{t("Message owner","యజమానికి సందేశం")}</button>}
  {chatReady&&<Link href="/rental-workspace?tab=messages" className="rr-button rr-outline w-full">{t("Open messages","సందేశాలు తెరవండి")}</Link>}
  {user&&["tenant","landlord"].includes(user.role)&&<button className="rr-button rr-outline w-full" onClick={()=>setReport(v=>!v)}>{t("Report listing","ప్రకటనపై ఫిర్యాదు")}</button>}
  {!user&&<Link href="/login" className="rr-button rr-outline w-full">{t("Sign in for messaging or reporting","సందేశం లేదా ఫిర్యాదు కోసం లాగిన్")}</Link>}
  {report&&<form className="grid gap-2" onSubmit={async e=>{e.preventDefault();const d=new FormData(e.currentTarget);if(await action("/property-reports",{property_id:id,reason:d.get("reason"),description:d.get("description")})){setSuccess(t("Report submitted for review.","ఫిర్యాదు పంపబడింది."));setReport(false)}}}><label className="grid gap-1">{t("Reason","కారణం")}<select name="reason" className="rounded-lg border p-2">{["incorrect_availability","duplicate","incorrect_rent","misleading_photos","suspicious_payment","impersonation","other"].map(r=><option key={r} value={r}>{rentalStatus(r,lang)}</option>)}</select></label><label className="grid gap-1">{t("Details","వివరాలు")}<textarea className="rounded-lg border p-2" name="description" required minLength={5} maxLength={1000}/></label><button className="rr-button rr-primary" disabled={busy}>{t("Submit report","ఫిర్యాదు పంపండి")}</button></form>}
  {error&&<p role="alert" className="text-red-700">{error}</p>}{success&&<p role="status" className="text-emerald-700">{success}</p>}
  {reviews.length>0&&<div className="space-y-2 border-t pt-3"><h3 className="font-bold">{t("Completed tenancy reviews","పూర్తయిన అద్దె సమీక్షలు")}</h3>{reviews.map(r=><div key={r.id} className="rounded-lg border p-2"><strong>{r.rating}/5</strong><p className="whitespace-pre-wrap break-words">{r.comment}</p></div>)}</div>}
 </section>
}
