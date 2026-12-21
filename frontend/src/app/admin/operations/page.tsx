"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowLeft, Clock, RefreshCw, ShieldCheck } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";

type Job = {job: string; status: string; observed_at: string | null; last_success_at: string | null; duration_ms: number | null};
type Snapshot = {checked_at: string; database: {status: string; query_ms: number}; jobs: Job[]; providers: Record<string,string>};
type AuditEvent = {id: string; actor_id: string; actor_role: string; target_id: string; action: string; fields: string[]; created_at: string};
const ACTIONS: Record<string,string> = {
  user_created: "User created", user_updated: "User updated", user_suspended: "User suspended",
  verification_updated: "Verification updated", grievance_resolved: "Grievance resolved",
};
const JOBS: Record<string,string> = {reminders: "Availability reminders", digests: "Rental digests", push: "Push notifications"};
const PAGE_SIZE = 25;
function time(value: string | null) {
  return value ? new Intl.DateTimeFormat("en-IN", {dateStyle:"medium", timeStyle:"short", timeZone:"Asia/Kolkata"}).format(new Date(value)) + " IST" : "Not recorded";
}
function Status({value}: {value: string}) {
  const green = value === "healthy" || value === "configured";
  const red = value === "failed" || value === "stale";
  return <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold ${green ? "bg-emerald-50 text-emerald-800" : red ? "bg-red-50 text-red-800" : "bg-slate-100 text-slate-700"}`}>{value.replaceAll("_"," ")}</span>;
}

export default function OperationsPage() {
  const {user} = useAppContext();
  const allowed = user?.role === "admin";
  const actor = user?.id;
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [entries, setEntries] = useState<AuditEvent[]>([]);
  const [action, setAction] = useState("");
  const [cursor, setCursor] = useState<{before: string; before_id: string} | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [healthBusy, setHealthBusy] = useState(true);
  const [auditBusy, setAuditBusy] = useState(true);
  const [healthError, setHealthError] = useState(false);
  const [auditError, setAuditError] = useState(false);

  useEffect(() => {
    setSnapshot(null);
    if (!allowed) return;
    const controller = new AbortController();
    setHealthBusy(true); setHealthError(false);
    clientApiFetch<Snapshot>("/api/v1/admin/operations", {signal: controller.signal})
      .then(value => {if (!controller.signal.aborted) setSnapshot(value);})
      .catch(() => {if (!controller.signal.aborted) setHealthError(true);})
      .finally(() => {if (!controller.signal.aborted) setHealthBusy(false);});
    return () => controller.abort();
  }, [allowed, actor, refresh]);

  useEffect(() => {
    setEntries([]);
    if (!allowed) return;
    const controller = new AbortController();
    const params = new URLSearchParams({limit: String(PAGE_SIZE)});
    if (action) params.set("action", action);
    if (cursor) {params.set("before", cursor.before); params.set("before_id", cursor.before_id);}
    setAuditBusy(true); setAuditError(false);
    clientApiFetch<AuditEvent[]>("/api/v1/admin/audit-events?" + params.toString(), {signal: controller.signal})
      .then(value => {if (!controller.signal.aborted) setEntries(value);})
      .catch(() => {if (!controller.signal.aborted) setAuditError(true);})
      .finally(() => {if (!controller.signal.aborted) setAuditBusy(false);});
    return () => controller.abort();
  }, [allowed, actor, action, cursor, refresh]);

  if (!allowed) return <section className="mx-auto max-w-lg rounded-2xl border bg-white p-6 text-center">
    <ShieldCheck className="mx-auto text-emerald-700" size={36}/>
    <h1 className="mt-3 text-xl font-bold">Administrator access required</h1>
    <p className="mt-2 text-sm text-slate-600">Sign in with an administrator account and MFA.</p>
    <Link href="/login" className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 text-white">Sign in</Link>
  </section>;

  const alerts = snapshot?.jobs.filter(job => ["failed","stale","unknown"].includes(job.status)) ?? [];
  return <div className="mx-auto min-w-0 max-w-6xl space-y-5 pb-8">
    <Link href="/admin" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-emerald-800"><ArrowLeft size={18}/> Admin dashboard</Link>
    <header className="flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-emerald-100 bg-white p-4 sm:p-6">
      <div className="min-w-0">
        <h1 className="flex items-center gap-2 text-xl font-extrabold text-slate-900 sm:text-2xl"><Activity className="shrink-0 text-emerald-700"/> System health &amp; audit</h1>
        <p className="mt-1 text-sm text-slate-600">Review the database, scheduled jobs and administrator activity.</p>
      </div>
      <button type="button" disabled={healthBusy || auditBusy} onClick={() => {setCursor(null);setRefresh(n=>n+1);}} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-emerald-700 px-4 text-sm font-semibold text-white disabled:opacity-60"><RefreshCw size={16}/> Refresh</button>
    </header>
    <section aria-label="System health" className="rounded-2xl border bg-white p-4 sm:p-5">
      <h2 className="text-lg font-bold">System health</h2>
      {healthBusy && <p role="status" className="mt-3 text-sm text-slate-600">Checking system health…</p>}
      {healthError && <p role="alert" className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-800">Health unavailable. Check the backend and database connection.</p>}
      {snapshot && <>
        <p className="mt-1 text-xs text-slate-500">Checked {time(snapshot.checked_at)}</p>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 p-3">
          <div><p className="font-semibold">Database query</p><p className="text-xs text-slate-600">SELECT 1 · {snapshot.database.query_ms} ms</p></div><Status value={snapshot.database.status}/>
        </div>
        {alerts.length > 0 && <div role="alert" className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900"><AlertTriangle size={18} className="shrink-0"/><span>{alerts.length} scheduled {alerts.length === 1 ? "job requires" : "jobs require"} attention.</span></div>}
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {snapshot.jobs.map(job => <article key={job.job} className="min-w-0 rounded-xl border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-semibold">{JOBS[job.job] || job.job}</h3><Status value={job.status}/></div>
            <dl className="mt-3 space-y-1 text-xs text-slate-600">
              <dt>Last run</dt><dd className="font-medium">{time(job.observed_at)}</dd><dt>Last success</dt><dd className="font-medium">{time(job.last_success_at)}</dd>
              {job.duration_ms !== null && <dd>{job.duration_ms} ms</dd>}
            </dl>
          </article>)}
        </div>
        <h3 className="mt-5 font-bold">Provider configuration</h3>
        <p className="mt-1 text-xs text-slate-600">Configured does not mean the external service is reachable. Use the operator live checks for validation.</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(snapshot.providers).map(([provider,status]) => <div key={provider} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 p-3"><span className="text-sm font-semibold capitalize">{provider}</span><Status value={status}/></div>)}
        </div>
      </>}
    </section>
    <section aria-label="Administrative audit history" className="rounded-2xl border bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-lg font-bold"><Clock size={20} className="text-emerald-700"/> Audit history</h2>
        <div className="flex min-w-0 flex-wrap items-center gap-2 text-sm font-semibold"><label htmlFor="audit-action">Action</label>
          <select id="audit-action" value={action} onChange={e=>{setCursor(null);setAction(e.target.value);}} className="min-h-11 max-w-full rounded-xl border bg-white px-3 font-normal"><option value="">All actions</option>{Object.entries(ACTIONS).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select>
        </div>
      </div>
      <p className="mt-2 text-xs text-slate-600">Successful actions only. Submitted field names are recorded, not passwords or private field values.</p>
      {auditBusy ? <p role="status" className="mt-4 text-sm">Loading audit history…</p> : auditError ? <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">Audit history could not be loaded. Refresh to retry.</p> : entries.length === 0 ? <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">No audit events found.</p> :
      <ul aria-label="Audit events" className="mt-4 space-y-2">
        {entries.map(event=><li key={event.id} className="min-w-0 rounded-xl border border-slate-200 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="font-semibold text-slate-900">{ACTIONS[event.action] || event.action}</p><time dateTime={event.created_at} className="text-xs text-slate-500">{time(event.created_at)}</time></div>
          <dl className="mt-2 grid gap-2 text-xs sm:grid-cols-2"><div className="min-w-0"><dt className="font-semibold">Actor ({event.actor_role.replaceAll("_"," ")})</dt><dd className="break-all font-mono text-slate-600">{event.actor_id}</dd></div><div className="min-w-0"><dt className="font-semibold">Target</dt><dd className="break-all font-mono text-slate-600">{event.target_id}</dd></div></dl>
          <p className="mt-2 break-words text-xs text-slate-600">Fields: {event.fields.join(", ") || "None"}</p>
        </li>)}
      </ul>}
      <div className="mt-4 flex flex-wrap gap-2"><button type="button" disabled={!cursor || auditBusy} onClick={()=>setCursor(null)} className="min-h-11 rounded-xl border px-4 text-sm font-semibold disabled:opacity-40">Newest</button><button type="button" disabled={entries.length!==PAGE_SIZE || auditBusy} onClick={()=>{const last=entries[entries.length-1];if(last)setCursor({before:last.created_at,before_id:last.id});}} className="min-h-11 rounded-xl border px-4 text-sm font-semibold disabled:opacity-40">Older events</button></div>
    </section>
  </div>;
}
