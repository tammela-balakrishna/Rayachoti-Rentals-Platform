"use client";
import Link from "next/link";
import { useEffect,useState } from "react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
type Payment = {id:string; property_id:string; user_id:string; razorpay_order_id:string; razorpay_payment_id:string|null; amount:number; currency:string; plan_purchased:string; plan_duration_days:number; status:"Pending"|"Completed"|"Failed"; paid_at:string|null; created_at:string};
export default function PaymentHistory(){
 const {user,lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const id=user&&(user.role==="landlord"||user.role==="admin")?user.id:null;
 const [snapshot,setSnapshot]=useState<{id:string;rows:Payment[]|null;failed:boolean}|null>(null);
 const [revision,reload]=useState(0),[filter,setFilter]=useState("all"),[page,setPage]=useState(1);
 useEffect(()=>{if(!id)return;const c=new AbortController();setSnapshot(null);
 clientApiFetch<Payment[]>("/api/v1/payments/me/history",{cache:"no-store",signal:c.signal}).then(rows=>{
  if(!Array.isArray(rows))throw new Error("Invalid ledger");if(!c.signal.aborted)setSnapshot({id,rows:rows.filter(row=>row.user_id===id),failed:false});
 }).catch(()=>{if(!c.signal.aborted)setSnapshot({id,rows:null,failed:true});});return()=>c.abort();},[id,revision]);
 const rows=snapshot?.id===id?snapshot?.rows:null;const failed=snapshot?.id===id&&snapshot?.failed;
 const status=(value:string)=>value==="Completed"?t("Completed","పూర్తయింది"):value==="Failed"?t("Failed","విఫలమైంది"):t("Pending verification","ధృవీకరణ పెండింగ్");
 const money=(p:Payment)=>p.currency==="INR"?new Intl.NumberFormat(lang==="te"?"te-IN":"en-IN",{style:"currency",currency:"INR"}).format(p.amount/100):"—";
 const date=(v:string|null)=>v?new Date(v).toLocaleDateString(lang==="te"?"te-IN":"en-IN",{timeZone:"Asia/Kolkata"}):"—";
 const filtered=rows?.filter(p=>filter==="all"||p.status===filter)||[];
 const pages=Math.max(1,Math.ceil(filtered.length/10));const current=Math.min(page,pages);
 function download(p:Payment){
  if(p.status!=="Completed"||p.user_id!==id||p.currency!=="INR")return;
  const content=["Rayachoti Rentals — Payment record","Operated by Bala Tech IT Solutions","Advertising plan: "+p.plan_purchased,"Amount (INR): "+(p.amount/100).toFixed(2),"Status: "+p.status,"Paid on: "+date(p.paid_at),"Order: "+p.razorpay_order_id,"Payment: "+(p.razorpay_payment_id||"Not recorded"),"Property reference: "+p.property_id,"This is a payment record, not a GST tax invoice."].join("\n");
  const url=URL.createObjectURL(new Blob([content],{type:"text/plain;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="rayachoti-payment-"+p.id.replace(/[^a-zA-Z0-9-]/g,"")+".txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 if(!id)return <section className="rr-surface p-5 space-y-3"><h1 className="text-xl font-bold">{t("Payment history","చెల్లింపు చరిత్ర")}</h1><p>{t("Owner accounts only.","యజమాని ఖాతాలకు మాత్రమే.")}</p><Link className="rr-button rr-outline" href={user?"/":"/login?next=%2Fdashboard%2Fpayments"}>{user?t("Browse properties","ఆస్తులు చూడండి"):t("Sign in","లాగిన్")}</Link></section>;
 return <section className="mx-auto max-w-4xl space-y-4"><header className="rr-surface p-4 sm:p-6"><Link href="/dashboard" className="text-sm font-semibold text-brand-700">{t("Back to dashboard","డాష్‌బోర్డ్‌కి తిరిగి")}</Link><h1 className="mt-2 text-2xl font-bold">{t("Payment history","చెల్లింపు చరిత్ర")}</h1><p className="text-sm text-slate-600">{t("Advertising plan transactions recorded by the server. Pending orders are not confirmed payments.","సర్వర్ నమోదు చేసిన ప్రకటన ప్లాన్ చెల్లింపులు. పెండింగ్ ఆర్డర్లు ధృవీకరించిన చెల్లింపులు కావు.")}</p></header>
 <div className="flex flex-wrap gap-2"><select aria-label={t("Payment status","చెల్లింపు స్థితి")} className="rr-input max-w-64" value={filter} onChange={e=>{setFilter(e.target.value);setPage(1);}}><option value="all">{t("All transactions","అన్ని చెల్లింపులు")}</option>{["Completed","Pending","Failed"].map(v=><option key={v} value={v}>{status(v)}</option>)}</select><button className="rr-button rr-outline" onClick={()=>reload(r=>r+1)}>{t("Refresh","తాజా వివరాలు")}</button></div>
 {failed?<p role="alert" className="rr-error">{t("Payment history unavailable. Refresh to try again.","చెల్లింపు చరిత్ర అందుబాటులో లేదు. మళ్లీ ప్రయత్నించండి.")}</p>:!rows?<p role="status" className="rr-surface p-5">{t("Loading…","లోడ్ అవుతోంది…")}</p>:!filtered.length?<p className="rr-surface p-5">{t("No matching transactions.","సరిపోయే చెల్లింపులు లేవు.")}</p>:<div className="space-y-3">{filtered.slice((current-1)*10,current*10).map(p=><article key={p.id} className="rr-surface p-4 space-y-2"><div className="flex flex-wrap justify-between gap-2"><h2 className="font-bold">{p.plan_purchased} {t("plan","ప్లాన్")}</h2><strong>{money(p)}</strong></div><p className={p.status==="Completed"?"text-emerald-800":p.status==="Failed"?"text-red-800":"text-amber-800"}>{status(p.status)}</p><dl className="grid gap-2 text-sm sm:grid-cols-2"><div><dt>{t("Order date","ఆర్డర్ తేదీ")}</dt><dd>{date(p.created_at)}</dd></div><div><dt>{t("Paid on","చెల్లించిన తేదీ")}</dt><dd>{date(p.paid_at)}</dd></div><div className="min-w-0"><dt>{t("Order reference","ఆర్డర్ రిఫరెన్స్")}</dt><dd className="break-all">{p.razorpay_order_id}</dd></div><div><dt>{t("Duration","అవధి")}</dt><dd>{p.plan_duration_days} {t("days","రోజులు")}</dd></div></dl>{p.status==="Completed"&&<button type="button" className="rr-button rr-outline" onClick={()=>download(p)}>{t("Download payment record","చెల్లింపు రికార్డు డౌన్‌లోడ్")}</button>}</article>)}</div>}
 {pages>1&&<nav aria-label={t("Payment pages","చెల్లింపు పేజీలు")} className="flex gap-2 items-center"><button className="rr-button rr-outline" disabled={current===1} onClick={()=>setPage(current-1)}>{t("Previous","వెనుకకు")}</button><span>{current} / {pages}</span><button className="rr-button rr-outline" disabled={current===pages} onClick={()=>setPage(current+1)}>{t("Next","తదుపరి")}</button></nav>}
 </section>;
}
