"use client";

import Link from "next/link";
import { FormEvent, useEffect, useRef, useState, type ReactNode } from "react";
import { Bot, ArrowUp, ArrowUpRight, RotateCcw, Mic, ShieldCheck } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import { formatINR, RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";

type Filters = Record<string, string | number | boolean | string[]>;
type Rental = {
  id: string; slug: string; title: string; rent_amount: number; security_deposit: number;
  bhk_type: string; neighborhood: string; furnishing: string; is_verified: boolean; available_from: string | null;
};
type Answer = {
  kind: "search" | "help" | "clarify"; source: "gemini" | "retrieval";
  answer: string; listings: Rental[]; filters: Filters; total: number;
  sources: { label: string; path: string }[];
};
type Turn = { question: string; answer?: Answer; error?: string };
type Recognition = {lang:string;continuous:boolean;interimResults:boolean;start:()=>void;abort:()=>void;stop:()=>void;
  onresult:((event:{results:ArrayLike<ArrayLike<{transcript:string}>>})=>void)|null; onend:(()=>void)|null;onerror:(()=>void)|null};

export const buttonClass="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-emerald-200 bg-white px-3 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-emerald-600 disabled:opacity-50";
export const primary=buttonClass+" !border-emerald-700 !bg-emerald-700 !text-white hover:!bg-emerald-800";

function searchLink(filters:Filters) {
  const q=new URLSearchParams();
  for (const [key,value] of Object.entries(filters)) {
    if (value===false) continue;
    for (const v of Array.isArray(value)?value:[value]) q.append(key,String(v));
  }
  return "/?"+q.toString()+"#listings-grid";
}
function safeHelpPath(path:string) {
  return ["/","/visits","/dashboard","/dashboard#owner-plans","/notifications","/compare","/requirements","/discover"].includes(path) ? path : "/";
}

export function RentalChat({compact=false,active=true,windowControls}: {compact?:boolean;active?:boolean;windowControls?:ReactNode}) {
  const {lang}=useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;
  const [turns,setTurns]=useState<Turn[]>([]);
  const [draft,setDraft]=useState("");
  const [busy,setBusy]=useState(false);
  const [filters,setFilters]=useState<Filters|null>(null);
  const [refine,setRefine]=useState(true);
  const [supported,setSupported]=useState(false);
  const [listening,setListening]=useState(false);
  const [voiceError,setVoiceError]=useState("");
  const request=useRef<AbortController|null>(null);
  const recognition=useRef<Recognition|null>(null);
  const log=useRef<HTMLDivElement>(null);
  const input=useRef<HTMLTextAreaElement>(null);
  useEffect(()=>{
    const w=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};
    setSupported(Boolean(w.SpeechRecognition||w.webkitSpeechRecognition));
    return ()=>{request.current?.abort();recognition.current?.abort();};
  },[]);
  useEffect(()=>{
    if(active&&turns.length&&log.current)log.current.scrollTop=log.current.scrollHeight;
  },[turns,busy,active]);
  useEffect(()=>{
    if(!active){recognition.current?.abort();setListening(false);}
  },[active]);

  function clear() {
    request.current?.abort();request.current=null;
    recognition.current?.abort();
    setTurns([]);setDraft("");setFilters(null);setRefine(true);setBusy(false);setVoiceError("");setListening(false);
    input.current?.focus();
  }
  async function send(message:string) {
    const question=message.trim();
    if(question.length<2||busy||request.current)return;
    recognition.current?.abort();setListening(false);setVoiceError("");
    const controller=new AbortController();request.current=controller;
    setBusy(true);setDraft("");
    setTurns(old=>[...old.slice(-19),{question}]);
    try {
      const answer=await clientApiFetch<Answer>("/api/v1/assistant/chat",{
        method:"POST",cache:"no-store",signal:controller.signal,
        body:JSON.stringify({message:question,language:lang,...(filters&&refine?{previous_filters:filters}:{})}),
      });
      if(controller.signal.aborted)return;
      setTurns(old=>old.map((t,i)=>i===old.length-1?{...t,answer}:t));
      if(answer.kind==="search"){setFilters(answer.filters);setRefine(true);}
    } catch {
      if(!controller.signal.aborted)setTurns(old=>old.map((t,i)=>i===old.length-1?{...t,error:tr("The assistant is unavailable or rate limited. Try again later or use regular search.","అసిస్టెంట్ అందుబాటులో లేదు లేదా పరిమితి చేరుకుంది. తర్వాత ప్రయత్నించండి లేదా సాధారణ శోధన చేయండి.")}:t));
    } finally {
      if(request.current===controller){request.current=null;setBusy(false);}
    }
  }
  function speak() {
    if(listening){recognition.current?.stop();return;}
    const w=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};
    const C=w.SpeechRecognition||w.webkitSpeechRecognition;if(!C)return;
    setVoiceError("");const r=new C();recognition.current=r;
    r.lang=lang==="te"?"te-IN":"en-IN";r.continuous=false;r.interimResults=false;
    r.onresult=e=>{let text="";for(let i=0;i<e.results.length;i++)text+=e.results[i][0].transcript+" ";setDraft(text.trim().slice(0,240));};
    r.onerror=()=>{setListening(false);setVoiceError(tr("Voice input failed. You can type instead.","వాయిస్ పనిచేయలేదు. టైప్ చేయవచ్చు."));};
    r.onend=()=>setListening(false);
    try{r.start();setListening(true);}catch{setVoiceError(tr("Microphone unavailable.","మైక్రోఫోన్ అందుబాటులో లేదు."));}
  }
  const examples=lang==="te"?["మాసాపేటలో 2BHK ₹8000 లోపు","యజమానిని ఎలా సంప్రదించాలి?","సందర్శన ఎలా ఏర్పాటు చేయాలి?"]:
    ["2BHK in Masapeta under ₹8,000","How do I contact owner?","How do I book a visit?"];
  const labels:Record<string,string>={neighborhood:tr("Locality","ప్రాంతం"),bhk_type:tr("Type","రకం"),min_rent:tr("Min rent","కనిష్ఠ అద్దె"),
    max_rent:tr("Max rent","గరిష్ఠ అద్దె"),target_tenant:tr("Tenant","అద్దెదారు"),furnishing:tr("Furnishing","ఫర్నిచర్"),verified_only:tr("Verified only","ధృవీకరించినవి"),amenity:tr("Amenities","సౌకర్యాలు"),q:tr("Keywords","పదాలు")};
  return <section className={compact?"flex h-full min-h-0 w-full min-w-0 flex-col overflow-hidden bg-white":"mx-auto w-full max-w-3xl min-w-0 overflow-hidden rounded-2xl border border-emerald-100 bg-white shadow-sm"}>
    <div className={compact?"flex shrink-0 items-center justify-between gap-1 bg-emerald-900 py-2 pl-7 pr-2 text-white":"flex flex-wrap items-center justify-between gap-3 border-b border-emerald-100 bg-emerald-50 px-4 py-3 sm:px-5"}>
      <div className="flex min-w-0 items-center gap-2">
        {!compact&&<Bot className="h-6 w-6 shrink-0 text-emerald-700" aria-hidden="true"/>}
        {compact&&<Bot className="hidden h-6 w-6 shrink-0 text-emerald-200 min-[380px]:block" aria-hidden="true"/>}
        <div className="min-w-0">
          <h2 className={compact?"text-sm font-bold leading-tight":"font-bold text-emerald-950"}>{tr("Rental assistant","అద్దె సహాయకుడు")}</h2>
          {!compact&&<p className="text-xs text-emerald-800">{tr("Live listing retrieval · Rayachoti only","ప్రస్తుత ఆస్తులు · రాయచోటి మాత్రమే")}</p>}
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-0.5">
        <button type="button" className={compact?"inline-flex h-11 w-11 items-center justify-center rounded-xl text-white hover:bg-white/15 focus-visible:outline-white":buttonClass} aria-label={tr("New chat","కొత్త చాట్")} title={tr("New chat","కొత్త చాట్")} onClick={clear}><RotateCcw aria-hidden="true" className="h-4 w-4"/>{!compact&&tr("New chat","కొత్త చాట్")}</button>
        {windowControls}
      </div>
    </div>
    <div ref={log} role="log" aria-label={tr("Conversation","సంభాషణ")} aria-live="polite" className={compact?"min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain bg-slate-50/60 p-3":"min-h-56 max-h-[56dvh] space-y-5 overflow-y-auto overscroll-contain p-3 sm:p-5"}>
      {turns.length===0&&<div className="space-y-3 py-2">
        <p className="font-semibold text-slate-800">{tr("What kind of rental are you looking for?","మీకు ఎలాంటి అద్దె ఆస్తి కావాలి?")}</p>
        <div className="grid gap-2">{examples.map(example=><button type="button" key={example} className={buttonClass+" !justify-between break-words text-left"} onClick={()=>{setDraft(example);input.current?.focus();}}>{example}<ArrowUpRight aria-hidden="true" className="h-4 w-4 shrink-0"/></button>)}</div>
      </div>}
      {turns.map((turn,index)=><div key={index} className="min-w-0 space-y-3">
        <p className="ml-auto w-fit max-w-[92%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-emerald-800 px-3 py-2.5 text-sm text-white">{turn.question}</p>
        {turn.answer&&<div className="space-y-3 rounded-2xl rounded-tl-sm border border-slate-200 bg-slate-50 p-3">
          <p className="text-xs font-semibold text-emerald-800">{turn.answer.source==="gemini"?tr("Gemini-assisted retrieval","Gemini సహాయంతో శోధన"):tr("Database & help retrieval","డేటాబేస్ మరియు సహాయ శోధన")}</p>
          <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-800">{turn.answer.answer}</p>
          {turn.answer.kind==="search"&&<><div className="flex flex-wrap gap-1.5">{Object.entries(turn.answer.filters).map(([k,v])=><span key={k} className="max-w-full break-words rounded-lg bg-white px-2 py-1 text-xs text-slate-700 ring-1 ring-slate-200">{labels[k]||k}: {k==="neighborhood"?RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===v)?.[lang==="te"?"nameTe":"nameEn"]||String(v):Array.isArray(v)?v.join(", "):v===true?tr("Yes","అవును"):String(v)}</span>)}</div>
          <p className="text-xs font-semibold text-slate-600">{turn.answer.total} {tr("matching listings","సరిపోయే ఆస్తులు")}</p>
          {turn.answer.listings.map(rental=><article key={rental.id} className="space-y-1.5 rounded-xl border bg-white p-3">
            <div className="flex flex-wrap items-start justify-between gap-1"><h3 className="min-w-0 break-words font-bold text-slate-900">{rental.title}</h3>{rental.is_verified&&<span className="flex items-center gap-1 text-xs font-semibold text-emerald-700"><ShieldCheck className="h-4 w-4"/>{tr("Verified","ధృవీకరించినది")}</span>}</div>
            <p className="break-words text-sm text-slate-600">{rental.bhk_type} · {rental.neighborhood} · {rental.furnishing}</p>
            <p className="font-bold text-emerald-900">{formatINR(rental.rent_amount)}<span className="text-xs font-normal"> / {tr("month","నెల")}</span></p>
            <p className="text-xs text-slate-600">{tr("Deposit","డిపాజిట్")}: {formatINR(rental.security_deposit)}{rental.available_from?" · "+tr("Available from","లభ్యం")+": "+rental.available_from:""}</p>
            <Link className={buttonClass} href={"/properties/"+encodeURIComponent(rental.slug)}>{tr("View rental","ఆస్తి చూడండి")}<ArrowUpRight className="h-4 w-4"/></Link>
          </article>)}
          <div className="flex flex-wrap gap-2"><Link className={buttonClass} href={searchLink(turn.answer.filters)}>{tr("Browse matching rentals","సరిపోయే ఆస్తులు చూడండి")}</Link>{turn.answer.total===0&&<Link className={buttonClass} href="/notifications">{tr("Set an alert","అలర్ట్ పెట్టండి")}</Link>}</div></>}
          {turn.answer.sources.length>0&&<div className="flex flex-wrap gap-2">{turn.answer.sources.map(s=><Link key={s.label} href={safeHelpPath(s.path)} className={buttonClass}>{s.label}<ArrowUpRight className="h-4 w-4 shrink-0"/></Link>)}</div>}
        </div>}
        {turn.error&&<p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{turn.error} <Link className="underline" href="/">{tr("Browse rentals","ఆస్తులు చూడండి")}</Link></p>}
      </div>)}
      {busy&&<p role="status" className="text-sm text-emerald-800">{tr("Searching current rental information…","ప్రస్తుత అద్దె సమాచారం వెతుకుతోంది…")}</p>}
    </div>
    <form className={compact?"max-h-[60%] shrink-0 space-y-2 overflow-y-auto overscroll-contain border-t border-slate-200 bg-white p-3":"space-y-2 border-t p-3 sm:p-4"} onSubmit={(e:FormEvent)=>{e.preventDefault();void send(draft);}}>
      {filters&&<label className="flex items-center gap-2 text-xs text-slate-700"><input type="checkbox" checked={refine} disabled={busy} onChange={e=>setRefine(e.target.checked)} className="h-4 w-4 accent-emerald-700"/>{tr("Refine previous search filters","గత శోధన ఫిల్టర్లను సవరించండి")}</label>}
      <label className="sr-only" htmlFor="rental-question">{tr("Ask about rentals","అద్దెల గురించి అడగండి")}</label>
      <textarea ref={input} id="rental-question" maxLength={240} rows={compact?1:2} value={draft} onChange={e=>setDraft(e.target.value)} disabled={busy} placeholder={tr("Ask about rentals…","అద్దెల గురించి అడగండి…")} className={"w-full rounded-xl border border-slate-300 p-3 text-base outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 "+(compact?"max-h-24 resize-none":"resize-y")}/>
      <div className="flex flex-wrap items-center justify-between gap-2">{supported?<button type="button" disabled={busy} onClick={speak} className={buttonClass}><Mic className="h-4 w-4"/>{listening?tr("Stop listening","ఆపండి"):tr("Speak","మాట్లాడండి")}</button>:<span className="text-xs text-slate-500">{tr("Type in English or Telugu","తెలుగు లేదా ఇంగ్లీష్ టైప్ చేయండి")}</span>}
      <button className={primary} disabled={busy||draft.trim().length<2} type="submit">{tr("Send","పంపండి")}<ArrowUp className="h-4 w-4"/></button></div>
      {voiceError&&<p role="alert" className="text-xs text-red-700">{voiceError}</p>}
      {compact?<details className="text-xs text-slate-500"><summary className="cursor-pointer py-1">{tr("Privacy · Don't share private information","గోప్యత · వ్యక్తిగత సమాచారం ఇవ్వవద్దు")}</summary><p className="text-xs text-slate-500">{tr("Questions may be sent to Gemini. Voice may be processed by your browser. Do not enter private information. Chat history is not saved by the app.","ప్రశ్నలు Geminiకి పంపవచ్చు. వాయిస్‌ను బ్రౌజర్ ప్రాసెస్ చేయవచ్చు. వ్యక్తిగత సమాచారం ఇవ్వవద్దు. చాట్ చరిత్రను యాప్ సేవ్ చేయదు.")}</p></details>:<p className="text-xs text-slate-500">{tr("Questions may be sent to Gemini. Voice may be processed by your browser. Do not enter private information. Chat history is not saved by the app.","ప్రశ్నలు Geminiకి పంపవచ్చు. వాయిస్‌ను బ్రౌజర్ ప్రాసెస్ చేయవచ్చు. వ్యక్తిగత సమాచారం ఇవ్వవద్దు. చాట్ చరిత్రను యాప్ సేవ్ చేయదు.")}</p>}
    </form>
  </section>;
}

