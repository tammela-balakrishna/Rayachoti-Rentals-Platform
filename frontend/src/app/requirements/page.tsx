"use client";

import Link from "next/link";
import { rentalStatus } from "@/lib/rental-operations-i18n";
import { useEffect, useState, type FormEvent } from "react";
import { Home, MapPin, CalendarDays, CheckCircle2, Send, ChevronLeft, ChevronRight } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import { BHK_OPTIONS, RAYACHOTI_NEIGHBORHOODS, formatINR, rentalTypeLabel } from "@/lib/rayachoti";
import type { BHKType } from "@/lib/types";

type RentalRequest = {
  id: string; bhk_type: BHKType; neighborhood_slug: string | null;
  max_rent: number; move_in_date: string | null; created_at: string;
  expires_at: string; status: "open" | "closed" | "expired";
};
type RequestPage = { items: RentalRequest[]; has_more: boolean };
type Match = {
  property_id: string; title: string; slug: string; rent_amount: number;
  security_deposit: number | null; neighborhood: string; already_offered: boolean; offer_id?:string|null; offer_status?:string|null;
};

const base = "/api/v1/rental-requirements";
const primary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2";
const secondary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-emerald-50 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
const field = "mt-1 block w-full min-w-0 min-h-12 rounded-xl border border-slate-300 bg-white px-3 py-2 text-base font-normal text-slate-900 focus:ring-2 focus:ring-emerald-600";
const localDate = (date: Date) => new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit"}).format(date);

export default function RequirementsPage() {
  const { user, loading } = useAuth();
  const { lang } = useAppContext();
  const te = lang === "te";
  if (loading) return <p role="status" className="py-16 text-center text-slate-600">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p>;
  if (!user) return <section className="mx-auto max-w-lg rounded-3xl border bg-white p-6 text-center sm:p-10">
    <Home className="mx-auto h-10 w-10 text-emerald-700" />
    <h1 className="mt-4 text-2xl font-bold">{te ? "నాకు అద్దె ఇల్లు కావాలి" : "I need a rental"}</h1>
    <p className="my-4 text-slate-600">{te ? "మీ అవసరాలను నమోదు చేయండి. సరిపోలే అద్దె ప్రకటనలను యజమానులు పంపగలరు." : "Post your rental needs and let local owners share matching available listings."}</p>
    <Link className={primary} href="/login?next=%2Frequirements">{te ? "లాగిన్ చేయండి" : "Sign in to continue"}</Link>
  </section>;
  if (!["tenant", "landlord"].includes(user.role)) return <section className="rounded-2xl bg-white p-6"><h1 className="text-xl font-bold">{te ? "అద్దె అవసరాలు" : "Rental requests"}</h1><p className="mt-2">{te ? "ఈ విభాగం అద్దెదారులు, యజమానులకు మాత్రమే." : "This area is available for tenants and landlords only."}</p><Link href="/" className="mt-3 inline-block text-emerald-700 underline">{te ? "హోమ్" : "Home"}</Link></section>;
  // A change of identity or role must discard all private request state.
  return <RequestWorkspace key={user.id + user.role} owner={user.role === "landlord"} />;
}

function RequestWorkspace({ owner }: { owner: boolean }) {
  const { lang } = useAppContext();
  const tr = (en: string, tel: string) => lang === "te" ? tel : en;
  const [data, setData] = useState<RequestPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [type, setType] = useState<BHKType>("1BHK");
  const [area, setArea] = useState("");
  const [budget, setBudget] = useState("");
  const [moveIn, setMoveIn] = useState("");
  const [share, setShare] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [matchError, setMatchError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setData(null); setError(""); setExpanded(null); setMatches(null);
    clientApiFetch<RequestPage>(base + (owner ? "/open" : "/mine") + "?offset=" + offset,
      { signal: controller.signal, cache: "no-store" })
      .then(value => { if (!controller.signal.aborted) setData(value); })
      .catch(() => { if (!controller.signal.aborted) setError("load"); });
    return () => controller.abort();
  }, [owner, offset, reload]);

  useEffect(() => {
    if (!expanded) return;
    const controller = new AbortController();
    setMatches(null); setMatchError(false);
    clientApiFetch<Match[]>(base + "/" + expanded + (owner ? "/eligible-properties" : "/offers"),
      { signal: controller.signal, cache: "no-store" })
      .then(value => { if (!controller.signal.aborted) setMatches(value); })
      .catch(() => { if (!controller.signal.aborted) setMatchError(true); });
    return () => controller.abort();
  }, [expanded, owner]);

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || !share) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await clientApiFetch(base, {method:"POST", body:JSON.stringify({
        bhk_type:type, neighborhood_slug:area || null, max_rent:Number(budget),
        move_in_date:moveIn || null, share_with_owners:true,
      })});
      setBudget(""); setMoveIn(""); setShare(false); setOffset(0); setReload(n => n + 1);
      setNotice("created");
    } catch (err) { setError(err instanceof Error && err.message.includes("maximum five") ? "limit" : "action"); }
    finally { setBusy(false); }
  }
  async function close(id: string) {
    if (busy || !window.confirm(tr("Close this request? Owners can no longer respond.", "ఈ అభ్యర్థనను మూసివేయాలా? ఇక యజమానులు స్పందించలేరు."))) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await clientApiFetch<RentalRequest>(base + "/" + id + "/close", {method:"POST"});
      setData(old => old ? {...old, items:old.items.map(r => r.id === id ? updated : r)} : old);
      setNotice("closed");
    } catch { setError("action"); } finally { setBusy(false); }
  }
  async function offer(id: string, prop: string) {
    if (busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await clientApiFetch<Match>(base + "/" + id + "/offers", {method:"POST", body:JSON.stringify({property_id:prop})});
      setMatches(old => old?.map(m => m.property_id === prop ? updated : m) ?? null);
      setNotice("sent");
    } catch { setError("action"); } finally { setBusy(false); }
  }

  async function respondToOffer(id:string, status:string) {
    if(busy)return;setBusy(true);setError("");
    try { await clientApiFetch(base+"/offers/"+id+"/response",{method:"PATCH",body:JSON.stringify({status})});
      setMatches(old=>old?.map(m=>m.offer_id===id?{...m,offer_status:status}:m)??null);
    } catch {setError("action")} finally {setBusy(false)}
  }

  const location = (slug: string | null) => {
    const a = RAYACHOTI_NEIGHBORHOODS.find(x => x.slug === slug);
    return a ? lang === "te" ? a.nameTe : a.nameEn : tr("Any area in Rayachoti", "రాయచోటిలో ఏ ప్రాంతమైనా");
  };
  const statusLabel = (status: RentalRequest["status"]) => status === "open" ? tr("Open", "తెరిచి ఉంది") : status === "closed" ? tr("Closed", "మూసివేయబడింది") : tr("Expired", "గడువు ముగిసింది");
  const dateLabel = (value: string) => new Intl.DateTimeFormat(lang === "te" ? "te-IN" : "en-IN", {dateStyle:"medium",timeZone:"Asia/Kolkata"}).format(new Date(value));
  return <section className="mx-auto max-w-5xl space-y-6">
    <div className="rounded-3xl bg-emerald-950 p-5 text-white sm:p-8">
      <h1 className="text-2xl font-extrabold sm:text-3xl">{owner ? tr("Local rental requests", "స్థానిక అద్దె అవసరాలు") : tr("I need a rental", "నాకు అద్దె ఇల్లు కావాలి")}</h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-emerald-100 sm:text-base">{owner
        ? tr("Find people looking for rentals in Rayachoti. Respond with your matching, available property.", "రాయచోటిలో అద్దె కోసం వెతుకుతున్న వారి అవసరాలు చూడండి. సరిపోలే అందుబాటులో ఉన్న మీ ఆస్తిని పంపండి.")
        : tr("Tell local owners what you need. Receive matching property listings without publishing your phone number or email.", "మీకు కావాల్సిన అద్దె వివరాలు చెప్పండి. మీ ఫోన్ నంబర్, ఈమెయిల్ చూపకుండా సరిపోలే ఆస్తుల వివరాలు పొందండి.")}</p>
    </div>
    <div aria-live="polite">
      {notice && <p className="rounded-xl bg-emerald-50 p-3 text-sm font-semibold text-emerald-900" role="status">{notice === "created" ? tr("Rental request published.", "అద్దె అభ్యర్థన నమోదు అయింది.") : notice === "sent" ? tr("Listing sent to the tenant.", "అద్దెదారుకు ప్రకటన పంపబడింది.") : tr("Rental request closed.", "అద్దె అభ్యర్థన మూసివేయబడింది.")}</p>}
      {error && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-900" role="alert">
        {error === "limit" ? tr("You can have five open requests. Close one before posting another.", "ఐదు అభ్యర్థనలు మాత్రమే తెరిచి ఉంచవచ్చు. ఇంకొకటి నమోదు చేసే ముందు ఒకటి మూసివేయండి.") : error === "load" ? tr("Could not load rental requests.", "అద్దె అభ్యర్థనలు లోడ్ కాలేదు.") : tr("Could not complete the action. Check your current policies, connection and listing availability, then try again.", "చర్య పూర్తి కాలేదు. నిబంధనలు, కనెక్షన్, ఆస్తి లభ్యతను తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.")}
        {error === "load" && <button className="ml-3 underline" onClick={()=>setReload(n=>n+1)}>{tr("Retry","మళ్లీ ప్రయత్నించండి")}</button>}
      </div>}
    </div>
    {!owner && <form onSubmit={create} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-6">
      <h2 className="text-xl font-bold">{tr("Post a rental request", "అద్దె అభ్యర్థన నమోదు చేయండి")}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="min-w-0 text-sm font-semibold">{tr("Property type", "ఆస్తి రకం")}
          <select className={field} value={type} onChange={e=>setType(e.target.value as BHKType)}>{BHK_OPTIONS.map(v=><option key={v} value={v}>{rentalTypeLabel(v,lang)}</option>)}</select>
        </label>
        <label className="min-w-0 text-sm font-semibold">{tr("Preferred locality", "ఇష్టమైన ప్రాంతం")}
          <select className={field} value={area} onChange={e=>setArea(e.target.value)}><option value="">{location(null)}</option>{RAYACHOTI_NEIGHBORHOODS.map(a=><option key={a.slug} value={a.slug}>{location(a.slug)}</option>)}</select>
        </label>
        <label className="min-w-0 text-sm font-semibold">{tr("Maximum monthly rent (₹)", "గరిష్ఠ నెల అద్దె (₹)")}
          <input className={field} type="number" min={1} max={10000000} step={1} required inputMode="numeric" value={budget} onChange={e=>setBudget(e.target.value)} placeholder="8000"/>
        </label>
        <label className="min-w-0 text-sm font-semibold">{tr("Preferred move-in date (optional)", "ఇంట్లో చేరే తేదీ (ఐచ్ఛికం)")}
          <input className={field} type="date" min={localDate(new Date())} max={localDate(new Date(Date.now()+180*86400000))} value={moveIn} onChange={e=>setMoveIn(e.target.value)}/>
        </label>
      </div>
      <p className="text-sm text-slate-600">{tr("Requests expire after 30 days. You can close a request earlier.", "అభ్యర్థనల గడువు 30 రోజులు. ముందే మూసివేయవచ్చు.")}</p>
      <label className="flex items-start gap-3 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-950">
        <input type="checkbox" required checked={share} onChange={e=>setShare(e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-emerald-700"/>
        {tr("Share these rental criteria with signed-in landlords. My name, phone and email are not shared.", "లాగిన్ చేసిన యజమానులతో ఈ అద్దె అవసరాలను పంచుకోవడానికి అంగీకరిస్తున్నాను. నా పేరు, ఫోన్, ఈమెయిల్ పంచుకోరు.")}
      </label>
      <button className={primary+" w-full sm:w-auto"} disabled={busy || !share}><Send className="h-4 w-4"/>{busy?tr("Please wait…","దయచేసి వేచి ఉండండి…"):tr("Publish request","అభ్యర్థన నమోదు చేయండి")}</button>
    </form>}
    <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-xl font-bold">{owner?tr("Open rental requests","తెరిచి ఉన్న అద్దె అభ్యర్థనలు"):tr("My rental requests","నా అద్దె అభ్యర్థనలు")}</h2><button disabled={busy} className={secondary} onClick={()=>setReload(n=>n+1)}>{tr("Refresh","రిఫ్రెష్")}</button></div>
    {!data && !error && <p role="status" className="text-slate-600">{tr("Loading requests…","అభ్యర్థనలు లోడ్ అవుతున్నాయి…")}</p>}
    {data?.items.length === 0 && <p className="rounded-2xl border border-dashed bg-white p-6 text-center text-slate-600">{owner?tr("No open requests yet.","ఇంకా అద్దె అభ్యర్థనలు లేవు."):tr("You have not posted a request yet.","మీరు ఇంకా అభ్యర్థన నమోదు చేయలేదు.")}</p>}
    {data?.items.map(r=><article key={r.id} className="min-w-0 space-y-3 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="text-lg font-bold">{rentalTypeLabel(r.bhk_type,lang)} · {formatINR(r.max_rent)} / {tr("month","నెల")}</h3><p className="mt-1 flex items-center gap-1 text-sm text-slate-600"><MapPin className="h-4 w-4 shrink-0"/>{location(r.neighborhood_slug)}</p></div><span className={"rounded-full px-3 py-1 text-xs font-bold "+(r.status==="open"?"bg-emerald-100 text-emerald-800":"bg-slate-100 text-slate-700")}>{statusLabel(r.status)}</span></div>
      <p className="flex flex-wrap items-center gap-1 text-sm text-slate-600"><CalendarDays className="h-4 w-4 shrink-0"/>{tr("Move-in","చేరే తేదీ")}: {r.move_in_date?dateLabel(r.move_in_date):tr("Flexible","అనుకూల తేదీ")} · {tr("Expires","గడువు")}: {dateLabel(r.expires_at)}</p>
      <div className="flex flex-wrap gap-2">
        <button className={secondary} disabled={busy} aria-expanded={expanded===r.id} aria-controls={"matches-"+r.id} onClick={()=>setExpanded(old=>old===r.id?null:r.id)}>{expanded===r.id?tr("Hide","దాచండి"):owner?tr("View matching listings","సరిపోలే ప్రకటనలు చూడండి"):tr("View owner responses","యజమానుల స్పందనలు")}</button>
        {!owner&&r.status==="open"&&<button className={secondary} disabled={busy} onClick={()=>void close(r.id)}>{tr("Close request","అభ్యర్థన మూసివేయండి")}</button>}
      </div>
      {expanded===r.id&&<div id={"matches-"+r.id} className="space-y-3 border-t border-slate-200 pt-3">
        {matchError?<p role="alert" className="text-sm text-red-700">{tr("Unable to load matching properties. Reopen this section to retry.","సరిపోలే ఆస్తులు లోడ్ కాలేదు. మళ్లీ తెరవండి.")}</p>:!matches?<p role="status">{tr("Loading…","లోడ్ అవుతోంది…")}</p>:matches.length===0?<p className="text-sm text-slate-600">{owner?tr("None of your available listings match this request.","మీ అందుబాటులో ఉన్న ఆస్తులు ఈ అవసరానికి సరిపోలడం లేదు."):tr("No matching available responses yet.","ఇంకా సరిపోలే స్పందనలు లేవు.")}</p>:matches.map(m=><div key={m.property_id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
          <div className="min-w-0"><p className="break-words font-semibold">{m.title}</p><p className="text-sm text-slate-600">{formatINR(m.rent_amount)} / {tr("month","నెల")} · {tr("Deposit","డిపాజిట్")} {m.security_deposit===null?tr("Not specified","తెలియదు"):formatINR(m.security_deposit)} · {m.neighborhood}</p></div>
          {owner?<button className={primary} disabled={busy||m.already_offered} onClick={()=>void offer(r.id,m.property_id)}>{m.already_offered?<><CheckCircle2 className="h-4 w-4"/>{tr("Sent","పంపబడింది")}</>:tr("Send listing","ప్రకటన పంపండి")}</button>:<Link className={primary} href={"/properties/"+encodeURIComponent(m.slug)}>{tr("View property","ఆస్తి చూడండి")}</Link>}
          {m.offer_status&&<span className="rounded-full bg-slate-100 px-2 py-1 text-xs">{rentalStatus(m.offer_status,lang)}</span>}
          {m.offer_id&&m.offer_status==="pending"&&r.status==="open"&&(owner?["withdrawn"]:["accepted","declined"]).map(status=><button key={status} className={secondary} disabled={busy} onClick={()=>void respondToOffer(m.offer_id!,status)}>{status==="accepted"?tr("Accept offer","ఆఫర్ అంగీకరించండి"):status==="declined"?tr("Decline offer","ఆఫర్ తిరస్కరించండి"):tr("Withdraw offer","ఆఫర్ ఉపసంహరించండి")}</button>)}
        </div>)}
      </div>}
    </article>)}
    {data && (offset>0||data.has_more) && <div className="flex justify-between gap-2"><button className={secondary} disabled={offset===0||busy} onClick={()=>setOffset(v=>Math.max(0,v-20))}><ChevronLeft className="h-4 w-4"/>{tr("Previous","మునుపటి")}</button><button className={secondary} disabled={!data.has_more||busy} onClick={()=>setOffset(v=>v+20)}>{tr("Next","తదుపరి")}<ChevronRight className="h-4 w-4"/></button></div>}
  </section>;
}

