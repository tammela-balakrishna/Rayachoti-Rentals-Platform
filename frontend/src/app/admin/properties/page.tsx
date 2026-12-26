"use client";
import {useCallback,useEffect,useState} from "react";
import {clientApiFetch} from "@/lib/api";
import {useAppContext} from "@/components/LanguageProvider";
import Link from "next/link";
import BulkPropertyImport from "@/components/BulkPropertyImport";

const API="/api/v1/admin/properties";
type Row={id:string;title:string;slug:string;neighborhood:string;rent_amount:number;owner:{name:string};is_verified:boolean;is_active:boolean;availability_state:string};
export default function AdminProperties(){
 const {user}=useAppContext();
 const [items,setItems]=useState<Row[]>([]),[total,setTotal]=useState(0),[offset,setOffset]=useState(0),[ids,setIds]=useState<string[]>([]),[authority,setAuthority]=useState(false),[available,setAvailable]=useState(false),[patch,setPatch]=useState('{"rent_amount": 6500}'),[busy,setBusy]=useState(false),[message,setMessage]=useState(""),[error,setError]=useState("");
 const load=useCallback(async()=>{const r=await clientApiFetch<{items:Row[];total:number}>(API+"?offset="+offset);setItems(r.items);setTotal(r.total);setIds([]);setAuthority(false);setAvailable(false)},[offset]);
 useEffect(()=>{if(user?.role==="admin")load().catch(e=>setError(e.message))},[user?.role,load]);
 async function action(action:"publish"|"unpublish"|"edit"){setBusy(true);setError("");setMessage("");try{const result=await clientApiFetch<{updated:number}>(API+"/bulk",{method:"POST",body:JSON.stringify({ids,action,changes:action==="edit"?JSON.parse(patch):null,confirm_authority:authority,confirm_availability:available})});await load();setMessage(`${result.updated} properties updated.`)}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}
 if(user?.role!=="admin")return <p>Admin access required.</p>;
 return <section className="min-w-0 space-y-5 p-1 sm:p-3"><header><h1 className="text-2xl font-bold">Property management</h1><p className="text-sm text-slate-600">Manage normal owner-listed rentals. No separate external listings.</p></header><BulkPropertyImport onImported={load}/>
 <section className="space-y-3 rounded-xl border bg-white p-4"><h2 className="text-lg font-bold">All properties ({total})</h2>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={items.length>0&&ids.length===items.length} onChange={e=>{setIds(e.target.checked?items.map(r=>r.id):[]);setAuthority(false);setAvailable(false)}}/>Select page ({ids.length} selected)</label>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={authority} onChange={e=>setAuthority(e.target.checked)}/>I am authorized to manage the selected properties and attached photos are genuine.</label>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={available} onChange={e=>setAvailable(e.target.checked)}/>Confirm current or scheduled availability of selected properties.</label>
 <div className="flex flex-wrap gap-2"><button className="rr-button rr-primary" disabled={busy||!ids.length||!authority||!available} onClick={()=>void action("publish")}>Publish selected</button><button className="rr-button rr-outline" disabled={busy||!ids.length||!authority} onClick={()=>void action("unpublish")}>Unpublish selected</button></div>
 <label className="block text-sm">Bulk edit — JSON property update fields<textarea className="mt-1 w-full rounded border p-2 font-mono" value={patch} onChange={e=>setPatch(e.target.value)} /></label><button className="rr-button rr-outline" disabled={busy||!ids.length||!authority} onClick={()=>void action("edit")}>Apply edit to selected</button>
 {error&&<p role="alert" className="text-red-700">{error}</p>}{message&&<p role="status" className="text-green-700">{message}</p>}
 {items.map(r=><article key={r.id} className="flex flex-wrap items-start justify-between gap-2 border-t py-3"><label className="flex min-w-0 gap-2"><input type="checkbox" checked={ids.includes(r.id)} onChange={e=>{setIds(old=>e.target.checked?[...old,r.id]:old.filter(id=>id!==r.id));setAuthority(false);setAvailable(false)}}/><span><strong className="break-words">{r.title}</strong><span className="block text-sm">{r.neighborhood} · ₹{r.rent_amount.toLocaleString("en-IN")} · {r.owner.name}</span><span className="block text-xs text-slate-600">{r.availability_state.replaceAll("_"," ")} · {r.is_verified?"Physically verified":"Not physically verified"}</span></span></label>{r.is_active&&<Link href={"/properties/"+r.slug} className="text-sm underline">View listing</Link>}</article>)}
 <div className="flex justify-between"><button className="rr-button rr-outline" disabled={offset===0||busy} onClick={()=>setOffset(Math.max(0,offset-50))}>Previous</button><button className="rr-button rr-outline" disabled={offset+50>=total||busy} onClick={()=>setOffset(offset+50)}>Next</button></div>
 </section></section>
}
