"use client";
import {useCallback,useEffect,useState} from "react";
import {clientApiFetch, uploadMediaFile} from "@/lib/api";
import {useAppContext} from "@/components/LanguageProvider";
import Link from "next/link";
import BulkPropertyImport from "@/components/BulkPropertyImport";

type Listing = {
  source_platform:string; locality:string; configuration:string; property_type:string|null;
  furnishing:string|null; bathrooms:number|null; area_sqft:number|null;
  monthly_rent_inr:number; deposit_inr:number|null; deposit_approximate:boolean;
  source_url:string|null; representative_image_url:string|null;
  rights_confirmed:boolean; published:boolean;
};
type RecordRow = Listing & {id:string;source_key:string;manager_id:string};
const API="/api/v1/admin/external-listings";
const empty:Listing={source_platform:"Admin collected",locality:"",configuration:"2 BHK",property_type:null,furnishing:null,bathrooms:null,area_sqft:null,monthly_rent_inr:0,deposit_inr:null,deposit_approximate:false,source_url:null,representative_image_url:null,rights_confirmed:false,published:false};
const inputClass="block w-full rounded-lg border border-slate-300 p-2 text-sm";
const platformOptions=["Admin collected","OLX India","Housing.com","MagicBricks","99acres"];
export default function AdminProperties(){
 const {user,lang}=useAppContext(); const t=(en:string,te:string)=>lang==="te"?te:en;
 const [items,setItems]=useState<RecordRow[]>([]),[form,setForm]=useState<Listing>(empty),[editing,setEditing]=useState<string|null>(null);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [page,setPage]=useState(0),[total,setTotal]=useState(0);
 const [selected,setSelected]=useState<string[]>([]),[publishRights,setPublishRights]=useState(false);
 const loadPage=useCallback(async(next:number)=>{const data=await clientApiFetch<{items:RecordRow[];total:number}>(API+`?limit=50&offset=${next*50}`);setItems(data.items);setTotal(data.total);setPage(next);setSelected([]);setPublishRights(false)},[]);
 const reload=useCallback(async()=>{await loadPage(0)},[loadPage]);
 useEffect(()=>{if(user?.role==="admin")reload().catch(e=>setError(e.message))},[user?.role,reload]);
 function change<K extends keyof Listing>(key:K,val:Listing[K]){setForm(f=>({...f,[key]:val}))}
 function select(row:RecordRow){const {id,source_key,manager_id,...fields}=row;void source_key;void manager_id;setEditing(id);setForm(fields);setNotice("");setError("")}
 async function action(fn:()=>Promise<void>){setBusy(true);setError("");setNotice("");try{await fn()}catch(e){setError(e instanceof Error?e.message:"Request failed.")}finally{setBusy(false)}}
 if(user?.role!=="admin")return <div className="p-6">Admin access required. <Link href="/login" className="underline">Sign in</Link></div>;
 return <section className="min-w-0 space-y-5 p-1 sm:p-3">
  <header><h1 className="text-2xl font-bold">{t("External property management","ఇతర వేదికల ఆస్తుల నిర్వహణ")}</h1><p className="mt-2 text-sm text-slate-600">Admin-managed rental references are not verified, available or bookable properties. Import and publish multiple references at once with permission to publish. Source links are optional.</p></header>
  <div className="flex flex-wrap gap-2"><button className="rr-button rr-outline" disabled={busy} onClick={()=>{setEditing(null);setForm(empty)}}>New reference</button><Link href="/external-listings" className="rr-button rr-outline">Public references</Link></div>
  <BulkPropertyImport onImported={reload} lang={lang}/>
  {error&&<p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}{notice&&<p role="status" className="rounded-lg bg-emerald-50 p-3 text-emerald-900">{notice}</p>}
  <div className="grid gap-5 xl:grid-cols-[1fr_1fr]">
   <div className="min-w-0 space-y-2"><h2 className="font-bold">Collected references ({total})</h2>{items.length===0&&<p className="text-sm text-slate-600">No references yet. Upload or paste your CSV or JSON data.</p>}
   {items.length>0&&<div className="space-y-2 rounded-lg border bg-white p-3 text-sm">
    <label className="flex items-center gap-2"><input type="checkbox" checked={selected.length===items.length} disabled={busy} onChange={e=>{setSelected(e.target.checked?items.map(r=>r.id):[]);setPublishRights(false)}}/>Select this page ({selected.length} selected)</label>
    <label className="flex items-start gap-2"><input type="checkbox" checked={publishRights} disabled={busy||selected.length===0} onChange={e=>setPublishRights(e.target.checked)}/>I have permission to publish all selected listings and photos.</label>
    <div className="flex flex-wrap gap-2">{[true,false].map(publish=><button key={String(publish)} type="button" className={`rr-button ${publish?"rr-primary":"rr-outline"}`} disabled={busy||selected.length===0||(publish&&!publishRights)} onClick={()=>void action(async()=>{const result=await clientApiFetch<{updated:number}>(API+"/bulk/publish",{method:"POST",body:JSON.stringify({ids:selected,publish,confirm_rights:publishRights})});await reload();setNotice(`${result.updated} references ${publish?"published":"unpublished"}.`)})}>{publish?"Publish selected":"Unpublish selected"}</button>)}</div>
   </div>}
   {items.map(row=><article key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border bg-white p-3"><div className="flex items-start gap-2"><input aria-label={`Select ${row.configuration} in ${row.locality}`} type="checkbox" checked={selected.includes(row.id)} disabled={busy} onChange={e=>{setSelected(old=>e.target.checked?[...old,row.id]:old.filter(id=>id!==row.id));setPublishRights(false)}}/><div><p className="font-semibold">{row.configuration} · {row.locality}</p><p className="text-sm">₹{row.monthly_rent_inr.toLocaleString("en-IN")} / month · {row.source_platform}</p><p className="text-xs text-slate-600">{row.published?"Published reference":"Private draft"} · Availability unconfirmed</p></div></div><button type="button" disabled={busy} onClick={()=>select(row)} className="rr-button rr-outline">Edit</button></article>)}{total>50&&<div className="flex flex-wrap items-center justify-between gap-2"><button type="button" disabled={busy||page===0} className="rr-button rr-outline" onClick={()=>void action(()=>loadPage(page-1))}>Previous</button><span className="text-sm">Page {page+1} of {Math.ceil(total/50)}</span><button type="button" disabled={busy||(page+1)*50>=total} className="rr-button rr-outline" onClick={()=>void action(()=>loadPage(page+1))}>Next</button></div>}</div>
   <form className="space-y-3 rounded-xl border bg-white p-4" onSubmit={e=>{e.preventDefault();void action(async()=>{await clientApiFetch(API+(editing?"/"+editing:""),{method:editing?"PUT":"POST",body:JSON.stringify(form)});await reload();setNotice("Reference saved.");setForm(empty);setEditing(null)})}}>
    <h2 className="font-bold">{editing?"Edit reference":"New reference"}</h2>
    <div className="grid gap-3 sm:grid-cols-2">
    <label>Source platform<select className={inputClass} value={form.source_platform} onChange={e=>{change("source_platform",e.target.value);change("source_url",null);change("rights_confirmed",false);change("published",false)}}>{platformOptions.map(p=><option key={p}>{p}</option>)}</select></label>
    <label>Locality<input required className={inputClass} value={form.locality} onChange={e=>change("locality",e.target.value)}/></label>
    <label>Configuration<input required className={inputClass} value={form.configuration} onChange={e=>change("configuration",e.target.value)}/></label>
    <label>Property type<input className={inputClass} value={form.property_type??""} onChange={e=>change("property_type",e.target.value||null)}/></label>
    <label>Monthly rent (₹)<input type="number" required min={1} className={inputClass} value={form.monthly_rent_inr||""} onChange={e=>change("monthly_rent_inr",Number(e.target.value))}/></label>
    <label>Area (sq.ft)<input type="number" min={1} className={inputClass} value={form.area_sqft??""} onChange={e=>change("area_sqft",e.target.value?Number(e.target.value):null)}/></label>
    <label>Deposit (₹)<input type="number" min={0} className={inputClass} value={form.deposit_inr??""} onChange={e=>{change("deposit_inr",e.target.value?Number(e.target.value):null);if(!e.target.value)change("deposit_approximate",false)}}/></label>
    <label>Furnishing<input className={inputClass} value={form.furnishing??""} onChange={e=>change("furnishing",e.target.value||null)}/></label>
    <label>Bathrooms<input type="number" min={0} className={inputClass} value={form.bathrooms??""} onChange={e=>change("bathrooms",e.target.value?Number(e.target.value):null)}/></label>
    <label className="flex items-center gap-2"><input type="checkbox" disabled={form.deposit_inr===null} checked={form.deposit_approximate} onChange={e=>change("deposit_approximate",e.target.checked)}/>Approximate deposit</label>
    </div>
    <label className="block">Original source listing URL (optional)<input type="url" className={inputClass} value={form.source_url??""} onChange={e=>{change("source_url",e.target.value||null);change("rights_confirmed",false);change("published",false)}}/></label>
    <div className="rounded-lg bg-slate-50 p-3"><label className="block text-sm font-medium">Representative photo<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} className="mt-2 block w-full text-sm" onChange={e=>{const file=e.target.files?.[0];if(file)void action(async()=>{change("representative_image_url",await uploadMediaFile(file,"image"));setNotice("Photo uploaded. Save the reference to attach it.")})}}/></label>{form.representative_image_url&&<><p className="mt-2 text-xs">Representative photo attached</p><button type="button" onClick={()=>change("representative_image_url",null)} className="text-sm underline">Remove photo</button></>}</div>
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={form.rights_confirmed} onChange={e=>{change("rights_confirmed",e.target.checked);if(!e.target.checked)change("published",false)}}/>I have permission to republish this listing information and the representative image.</label>
    <label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={!form.rights_confirmed} checked={form.published} onChange={e=>change("published",e.target.checked)}/>Publish as availability unconfirmed</label>
    <button type="submit" disabled={busy} className="rr-button rr-primary w-full">{busy?"Working…":"Save reference"}</button>
   </form>
  </div>
 </section>
}
