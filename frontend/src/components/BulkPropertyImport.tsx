"use client";

import { useEffect, useState } from "react";
import { clientApiFetch, uploadMediaFile } from "@/lib/api";

const API = "/api/v1/admin/external-listings/bulk";
const LIMIT = 256000;
type Format = "csv" | "json";
type Row = {
  row: number; status: "valid" | "invalid" | "duplicate"; errors: string[];
  data: { locality: string; configuration: string; monthly_rent_inr: number; representative_image_url: string | null } | null;
};
type Preview = { rows: Row[]; valid: number; invalid: number; duplicates: number; ignored_columns: string[] };
type History = { batch_id: string; created_at: string; total: number; created: number; skipped: number; published: number };
const example = { listing_id: "example-001", source_platform: "Admin collected", locality: "Kothapeta", configuration: "2 BHK", property_type: "House", furnishing: "", bathrooms: 2, area_sqft: 900, monthly_rent_inr: 7000, deposit_inr: "", deposit_approximate: false, source_url: "", representative_image_url: "", rights_confirmed: false, published: false };

function download(filename: string, text: string, mime: string) {
  const url = URL.createObjectURL(new Blob([text], { type: mime }));
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function BulkPropertyImport({ onImported, lang }: { onImported: () => Promise<void>; lang: string }) {
  const t = (en: string, te: string) => lang === "te" ? te : en;
  const [format, setFormat] = useState<Format>("csv");
  const [data, setData] = useState("");
  const [images, setImages] = useState<Record<number, string>>({});
  const [preview, setPreview] = useState<Preview | null>(null);
  const [history, setHistory] = useState<History[]>([]);
  const [busy, setBusy] = useState(false);
  const [confirmRights, setConfirmRights] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  async function loadHistory() {
    const result = await clientApiFetch<{items: History[]}>(API + "/history");
    setHistory(result.items);
  }
  useEffect(() => { loadHistory().catch(() => setError("Could not load import history.")); }, []);
  function reset(content: string, kind: Format) {
    setData(content); setFormat(kind); setImages({}); setPreview(null); setError(""); setNotice(""); setConfirmRights(false);
  }
  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed."); }
    finally { setBusy(false); }
  }
  const request = (photoOverrides = images, publish = false) => ({
    method: "POST", body: JSON.stringify({format, data, images: photoOverrides, publish, confirm_rights: publish && confirmRights})
  });
  async function validate(photoOverrides = images) {
    setPreview(null);
    setPreview(await clientApiFetch<Preview>(API + "/preview", request(photoOverrides)));
  }
  async function submit(publish: boolean) {
    try {
      const result = await clientApiFetch<{created:number;skipped:number;published:number}>(API + "/import", request(images, publish));
      reset("", format);
      setNotice(`${result.created} imported · ${result.published} published · ${result.skipped} duplicates skipped.`);
      await Promise.all([onImported(), loadHistory()]);
    } catch (err) {
      // Show per-row validation errors without requiring a separate preview first.
      try { setPreview(await clientApiFetch<Preview>(API + "/preview", request(images, publish))); } catch { /* original error is more useful */ }
      throw err;
    }
  }
  function template(kind: Format) {
    if (kind === "json") download("property-import-template.json", JSON.stringify([example], null, 2), "application/json");
    else download("property-import-template.csv", Object.keys(example).join(",") + "\r\n" + Object.values(example).map(v => '"' + String(v).replaceAll('"', '""') + '"').join(",") + "\r\n", "text/csv;charset=utf-8");
  }
  return <section className="min-w-0 space-y-4 rounded-xl border bg-white p-4 sm:p-5" aria-labelledby="bulk-title">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 id="bulk-title" className="text-lg font-bold">{t("Bulk property import", "ఆస్తుల బల్క్ దిగుమతి")}</h2>
        <p className="mt-1 text-sm text-slate-600">{t("Import up to 100 rental references at once. Publish immediately or save as drafts. Listings remain unverified and non-bookable.", "100 వరకు అద్దె వివరాలను ఒకేసారి దిగుమతి చేసి ప్రచురించండి లేదా డ్రాఫ్ట్‌లుగా సేవ్ చేయండి. ఇవి ధృవీకరించిన ఆస్తులు కావు.")}</p></div>
      <div className="flex flex-wrap gap-2"><button type="button" className="rr-button rr-outline" onClick={() => template("csv")}>CSV template</button><button type="button" className="rr-button rr-outline" onClick={() => template("json")}>JSON template</button></div>
    </div>
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="block text-sm font-medium">{t("Format", "ఫార్మాట్")}<select disabled={busy} value={format} onChange={e => reset("", e.target.value as Format)} className="mt-1 w-full rounded-lg border p-2"><option value="csv">CSV</option><option value="json">JSON</option></select></label>
      <label className="block text-sm font-medium">{t("Choose CSV or JSON file", "CSV లేదా JSON ఫైల్ ఎంచుకోండి")}<input type="file" accept=".csv,.json,text/csv,application/json" disabled={busy} className="mt-1 block w-full rounded-lg border border-dashed p-2 text-sm" onChange={e => {
        const file = e.target.files?.[0]; e.target.value = "";
        if (!file) return;
        const extension = file.name.split(".").pop()?.toLowerCase();
        if (extension !== "csv" && extension !== "json") { setError("Choose a CSV or JSON file."); return; }
        if (file.size > LIMIT * 4) { setError("File exceeds the import size limit."); return; }
        void run(async () => { const content = await file.text(); if (content.length > LIMIT) throw new Error("File exceeds the import size limit."); reset(content, extension); });
      }}/></label>
    </div>
    <label className="block text-sm font-medium">{t("Or paste CSV / JSON data", "లేదా CSV / JSON డేటాను పేస్ట్ చేయండి")}
      <textarea spellCheck={false} disabled={busy} rows={6} maxLength={LIMIT} value={data} onChange={e => reset(e.target.value, format)} className="mt-1 w-full rounded-lg border p-3 font-mono text-sm" placeholder={format === "csv" ? "locality,configuration,monthly_rent_inr" : '[{"locality":"Kothapeta", ...}]'}/>
    </label>
    <label className="flex items-start gap-2 rounded-lg bg-slate-50 p-3 text-sm"><input type="checkbox" checked={confirmRights} disabled={busy} onChange={e => setConfirmRights(e.target.checked)}/><span>{t("I have permission to publish all listing details and photos in this batch. Availability and ownership are unconfirmed.", "ఈ బ్యాచ్‌లోని వివరాలు, చిత్రాలను ప్రచురించడానికి నాకు అనుమతి ఉంది. యాజమాన్యం, అందుబాటు నిర్ధారించలేదు.")}</span></label>
    <div className="flex flex-wrap gap-2">
      <button type="button" disabled={busy || !data.trim() || !confirmRights} className="rr-button rr-primary" onClick={() => void run(() => submit(true))}>{t("Import and publish all", "అన్నీ దిగుమతి చేసి ప్రచురించండి")}</button>
      <button type="button" disabled={busy || !data.trim()} className="rr-button rr-outline" onClick={() => void run(() => submit(false))}>{t("Import as drafts", "డ్రాఫ్ట్‌లుగా దిగుమతి చేయండి")}</button>
    </div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{notice}</p>}
    <div className="flex flex-wrap gap-2">
      <button type="button" className="rr-button rr-primary" disabled={busy || !data.trim()} onClick={() => void run(() => validate())}>{busy ? "Working…" : t("Validate and preview", "ధృవీకరించి ప్రివ్యూ చూడండి")}</button>
      <button type="button" className="rr-button rr-outline" disabled={busy || !data} onClick={() => reset("", format)}>{t("Clear", "తొలగించు")}</button>
    </div>
    {preview && <div className="space-y-3">
      <div aria-live="polite" className="grid grid-cols-3 gap-2 text-center text-sm">
        <div className="rounded-lg bg-emerald-50 p-2"><strong className="block text-lg text-emerald-800">{preview.valid}</strong> Valid</div>
        <div className="rounded-lg bg-red-50 p-2"><strong className="block text-lg text-red-800">{preview.invalid}</strong> Invalid</div>
        <div className="rounded-lg bg-amber-50 p-2"><strong className="block text-lg text-amber-800">{preview.duplicates}</strong> Duplicates</div>
      </div>
      {preview.ignored_columns.length > 0 && <p className="break-words text-sm text-amber-800">These source/extra details are not stored: {preview.ignored_columns.join(", ")}.</p>}
      <p className="text-sm text-slate-600">Only Cloudinary images uploaded by your admin account are accepted. Stock photos must be representative, not presented as actual property photos. Up to 15 distinct images per batch.</p>
      <div className="max-h-[32rem] overflow-auto rounded-lg border">
        <table className="w-full min-w-[560px] text-left text-sm"><thead className="sticky top-0 bg-slate-100"><tr><th className="p-2">Row</th><th className="p-2">Property</th><th className="p-2">Status</th><th className="p-2">Representative photo</th></tr></thead>
          <tbody>{preview.rows.map(row => <tr key={row.row} className="border-t align-top">
            <td className="p-2">{row.row}</td><td className="p-2">{row.data ? <>{row.data.configuration} · {row.data.locality}<br/>₹{row.data.monthly_rent_inr.toLocaleString("en-IN")}</> : "—"}</td>
            <td className="max-w-60 break-words p-2"><strong className={row.status === "valid" ? "text-emerald-700" : row.status === "invalid" ? "text-red-700" : "text-amber-700"}>{row.status}</strong>{row.errors.map((err, i) => <p key={i} className="text-xs">{err}</p>)}</td>
            <td className="p-2">{row.status === "valid" && <><label className="block text-xs">{row.data?.representative_image_url ? "Photo selected — replace" : "Upload photo"}<input aria-label={`Upload representative photo for row ${row.row}`} type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} className="mt-1 block max-w-40 text-xs" onChange={e => {
              const file = e.target.files?.[0]; e.target.value = ""; if (!file) return;
              if (!images[row.row] && Object.keys(images).length >= 15) { setError("Maximum 15 photo uploads per batch."); return; }
              void run(async () => { const url = await uploadMediaFile(file, "image"); const next = {...images, [row.row]: url}; setImages(next); await validate(next); });
            }}/></label></>}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <div className="flex flex-wrap gap-2">
        {preview.invalid > 0 && <button type="button" className="rr-button rr-outline" onClick={() => download("property-import-errors.json", JSON.stringify(preview.rows.filter(r => r.status === "invalid").map(r => ({row:r.row,errors:r.errors})), null, 2), "application/json")}>Download errors</button>}
      </div>
    </div>}
    <details className="rounded-lg border p-3"><summary className="cursor-pointer font-semibold">{t("Import history", "దిగుమతి చరిత్ర")} ({history.length})</summary>
      <div className="mt-2 space-y-2">{history.length === 0 ? <p className="text-sm text-slate-600">No completed bulk imports.</p> : history.map(h => <div key={h.batch_id} className="flex flex-wrap justify-between gap-2 border-t pt-2 text-sm"><span>{new Date(h.created_at).toLocaleString("en-IN")}</span><span>{h.created} created · {h.published ?? 0} published · {h.skipped} skipped · {h.total} total</span></div>)}</div>
    </details>
  </section>;
}
