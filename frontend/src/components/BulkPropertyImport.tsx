"use client";
import {useEffect,useState} from "react";
import {clientApiFetch,uploadMediaFile} from "@/lib/api";
const API="/api/v1/admin/properties";
type Owner={id:string;name:string;has_contact:boolean};
type Preview={rows:{title:string;duplicate:boolean;test:boolean}[];owner:string;has_contact:boolean};
type Batch={id:string;imported:number;skipped:number;published:number;created_at:string};
export default function BulkPropertyImport({onImported}:{onImported:()=>Promise<void>}){
 const [format,setFormat]=useState<"json"|"csv">("json"),[content,setContent]=useState(""),[owners,setOwners]=useState<Owner[]>([]),[owner,setOwner]=useState(""),[q,setQ]=useState(""),[authority,setAuthority]=useState(false),[available,setAvailable]=useState(false),[publish,setPublish]=useState(false),[preview,setPreview]=useState<Preview|null>(null),[history,setHistory]=useState<Batch[]>([]),[busy,setBusy]=useState(false),[message,setMessage]=useState(""),[error,setError]=useState("");
 const [photoRow,setPhotoRow]=useState(1);
 useEffect(()=>{clientApiFetch<Owner[]>(API+"/owners?q="+encodeURIComponent(q)).then(setOwners).catch(e=>setError(e.message))},[q]);
 useEffect(()=>{clientApiFetch<Batch[]>(API+"/history").then(setHistory).catch(e=>setError(e.message))},[]);
 function reset(){setPreview(null);setAuthority(false);setAvailable(false)}
 async function run(fn:()=>Promise<void>){setBusy(true);setError("");setMessage("");try{await fn()}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}
 const body=()=>JSON.stringify({format,content,owner_id:owner||null,publish,confirm_authority:authority,confirm_availability:available});
 async function download(kind:"csv"|"json"){
  // Template is derived directly from PropertyCreate by the backend.
  const data=await clientApiFetch<{content:string;filename:string}>(API+"/template?format="+kind);
  const blob=new Blob([data.content],{type:kind==="json"?"application/json":"text/csv"});
  const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=data.filename;a.click();URL.revokeObjectURL(url);
 }
 return <section className="space-y-3 rounded-xl border bg-white p-4">
 <h2 className="text-lg font-bold">Bulk import properties</h2><p className="text-sm text-slate-600">Use the normal listing fields. Import up to 100 properties; Free plan permits five photos and no video. Only attach actual photos for which you have permission. Unknown deposit, furnishing, tenant preference or exact address may be left null; these are displayed as not specified. Test rows must stay private.</p>
 <div className="flex flex-wrap gap-2">{(["json","csv"] as const).map(k=><button key={k} disabled={busy} className="rr-button rr-outline" onClick={()=>void run(()=>download(k))}>Download {k.toUpperCase()} template</button>)}</div>
 <div className="grid gap-3 sm:grid-cols-2"><label className="block text-sm">Find existing owner<input className="mt-1 w-full rounded border p-2" value={q} onChange={e=>setQ(e.target.value)} placeholder="Search owner name"/></label><label className="block text-sm">Assign owner<select value={owner} onChange={e=>{setOwner(e.target.value);reset()}} className="mt-1 w-full rounded border p-2"><option value="">My administrator profile</option>{owners.map(o=><option key={o.id} value={o.id}>{o.name}{!o.has_contact?" (no contact phone)":""}</option>)}</select></label></div>
 <label className="block text-sm">Upload CSV or JSON<input type="file" accept=".csv,.json" className="mt-1 block w-full" disabled={busy} onChange={e=>{const file=e.target.files?.[0];if(file)void run(async()=>{if(file.size>300000)throw Error("Maximum file size 300 KB.");setFormat(file.name.toLowerCase().endsWith(".csv")?"csv":"json");setContent(await file.text());reset()})}}/></label>
 <label className="block text-sm">Data format<select className="ml-2 rounded border p-2" value={format} onChange={e=>{setFormat(e.target.value as "json"|"csv");reset()}}><option value="json">JSON</option><option value="csv">CSV</option></select></label>
 <label className="block text-sm">Paste property data<textarea className="mt-1 min-h-48 w-full rounded border p-2 font-mono text-xs" value={content} onChange={e=>{setContent(e.target.value);reset()}} placeholder='[{"title":"...", ...}]'/></label>
 {format==="json"&&<div className="flex flex-wrap items-center gap-2 text-sm"><label>Photo row <input type="number" min={1} max={100} value={photoRow} onChange={e=>setPhotoRow(Number(e.target.value))} className="w-20 rounded border p-2"/></label><label>Upload actual property photo <input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f)void run(async()=>{const rows=JSON.parse(content);const row=rows[photoRow-1];if(!row)throw Error("Choose an existing JSON row.");if((row.images??[]).length>=5)throw Error("Maximum five photos.");row.images=[...(row.images??[]),await uploadMediaFile(f,"image")];setContent(JSON.stringify(rows,null,2));reset()})}}/></label></div>}
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={authority} onChange={e=>setAuthority(e.target.checked)}/>I own or am authorized to manage these properties; information and photos are genuine and permitted.</label>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={publish} onChange={e=>{setPublish(e.target.checked);setAvailable(false)}}/>Publish immediately instead of saving private drafts</label>
 {publish&&<label className="flex gap-2 text-sm"><input type="checkbox" checked={available} onChange={e=>setAvailable(e.target.checked)}/>I confirmed current or specified future availability. This is not physical verification.</label>}
 <div className="flex flex-wrap gap-2"><button disabled={busy||!content} className="rr-button rr-outline" onClick={()=>void run(async()=>setPreview(await clientApiFetch<Preview>(API+"/preview",{method:"POST",body:body()})))}>Validate / preview</button><button disabled={busy||!content||!authority||(publish&&!available)} className="rr-button rr-primary" onClick={()=>void run(async()=>{const r=await clientApiFetch<Batch>(API+"/import",{method:"POST",body:body()});setMessage(`Imported ${r.imported}; skipped duplicates ${r.skipped}; published ${r.published}.`);setContent("");reset();setHistory(await clientApiFetch<Batch[]>(API+"/history"));await onImported()})}>{busy?"Working…":publish?"Import and publish":"Import drafts"}</button></div>
 {preview&&<div className="rounded border p-3 text-sm"><p>Owner: {preview.owner} · {preview.has_contact?"Contact present":"No contact phone"}</p><ul className="max-h-48 overflow-auto">{preview.rows.map((r,i)=><li key={i}>{i+1}. {r.title} — {r.duplicate?"Duplicate (skip)":r.test?"Test (draft only)":"Valid fields"}</li>)}</ul></div>}
 {error&&<p role="alert" className="text-red-700">{error}</p>}{message&&<p role="status" className="text-green-700">{message}</p>}
 <details><summary className="cursor-pointer font-semibold">Import history</summary><ul className="space-y-2 text-sm">{history.map(b=><li key={b.id} className="border-b py-2">{new Date(b.created_at).toLocaleString()} · {b.imported} imported · {b.skipped} skipped · {b.published} published</li>)}</ul></details>
 </section>
}
