"use client";
import {useEffect,useRef,useState} from "react";
import {Camera,ImagePlus,ExternalLink} from "lucide-react";
import {clientApiFetch} from "@/lib/api";
import {useAppContext} from "@/components/LanguageProvider";

type Attachment={id:string;format:string;size_bytes:number;created_at:string};
type Sign={attachment_id:string;upload_url:string;fields:Record<string,string|number>};
export function MaintenancePhotos({requestId,resolved}:{requestId:string;resolved:boolean}){
 const {user,lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const base="/api/v1/rental-operations/maintenance/"+requestId+"/attachments";
 const [items,setItems]=useState<Attachment[]|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false),[progress,setProgress]=useState(0);
 const [pending,setPending]=useState<string|null>(null),[link,setLink]=useState<{id:string;url:string;expires:number}|null>(null),[version,refresh]=useState(0);
 const input=useRef<HTMLInputElement>(null);
 const generation=useRef(0);
 useEffect(()=>{generation.current++;setItems(null);setLink(null);setPending(null);setError("");setBusy(false);return()=>{generation.current++}},[requestId,user?.id]);
 useEffect(()=>{const c=new AbortController();clientApiFetch<{items:Attachment[]}>(base,{signal:c.signal}).then(d=>{if(!c.signal.aborted)setItems(d.items)}).catch(()=>{if(!c.signal.aborted)setError(t("Unable to load photos.","ఫోటోలు లోడ్ కాలేదు."))});return()=>c.abort()},[base,version,user?.id,lang]);
 async function confirm(id:string){
  await clientApiFetch(base+"/"+id+"/confirm",{method:"POST"});
 }
 async function upload(file:File){
  if(!["image/jpeg","image/png","image/webp"].includes(file.type)||file.size<1||file.size>5*1024*1024){setError(t("Choose a JPEG, PNG or WebP photo up to 5 MB.","5 MB వరకు JPEG, PNG లేదా WebP ఫోటో ఎంచుకోండి."));return}
  const g=generation.current;
  setBusy(true);setError("");setProgress(0);
  try{
   const signed=await clientApiFetch<Sign>(base+"/sign",{method:"POST",body:JSON.stringify({content_type:file.type,file_size_bytes:file.size})});
   if(g!==generation.current)return;
   if(!/^https:\/\/api\.cloudinary\.com\//.test(signed.upload_url))throw new Error("Invalid upload destination");
   const form=new FormData();Object.entries(signed.fields).forEach(([k,v])=>form.append(k,String(v)));form.append("file",file);
   await new Promise<void>((resolve,reject)=>{const xhr=new XMLHttpRequest();xhr.open("POST",signed.upload_url);xhr.timeout=120000;xhr.upload.onprogress=e=>{if(e.lengthComputable&&g===generation.current)setProgress(Math.round(e.loaded/e.total*100))};xhr.onload=()=>xhr.status>=200&&xhr.status<300?resolve():reject(new Error("Upload failed"));xhr.onerror=xhr.ontimeout=()=>reject(new Error("Upload interrupted"));xhr.send(form)});
   if(g!==generation.current)return;
   setPending(signed.attachment_id);await confirm(signed.attachment_id);
   if(g!==generation.current)return;
   setPending(null);refresh(v=>v+1);
  }catch{if(g===generation.current)setError(t("Photo upload or confirmation failed. Retry confirmation if available.","ఫోటో అప్‌లోడ్ లేదా నిర్ధారణ విఫలమైంది. అవకాశం ఉంటే నిర్ధారణ మళ్లీ ప్రయత్నించండి."))}
  finally{if(g===generation.current){setBusy(false);if(input.current)input.current.value=""}}
 }
 return <section className="min-w-0 rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-3">
  <div className="flex flex-wrap items-center justify-between gap-2"><h4 className="flex items-center gap-2 font-semibold"><Camera size={18}/>{t("Private photos","ప్రైవేట్ ఫోటోలు")}</h4><span className="text-xs text-slate-600">{items?.length??"—"}/5</span></div>
  {!items&&!error&&<p role="status" className="text-sm">{t("Loading photos…","ఫోటోలు లోడ్ అవుతున్నాయి…")}</p>}
  {items?.length===0&&<p className="text-sm text-slate-600">{t("No photos attached.","ఫోటోలు జోడించలేదు.")}</p>}
  <div className="grid gap-2 sm:grid-cols-2">{items?.map((item,index)=><div key={item.id} className="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-lg border bg-white p-3"><div className="min-w-0"><p className="font-medium">{t("Photo","ఫోటో")} {index+1}</p><p className="text-xs text-slate-600">{Math.ceil(item.size_bytes/1024)} KB · {item.format.toUpperCase()}</p></div>
   {link?.id===item.id&&link.expires>Date.now()?<a href={link.url} target="_blank" rel="noopener noreferrer" className="rr-button rr-outline"><ExternalLink size={16}/>{t("Open photo","ఫోటో తెరవండి")}</a>:<button type="button" className="rr-button rr-outline" disabled={busy} onClick={async()=>{const g=generation.current;setBusy(true);setError("");try{const response=await clientApiFetch<{url:string;expires_in:number}>(base+"/"+item.id+"/download");if(g!==generation.current)return;if(!/^https:\/\/api\.cloudinary\.com\//.test(response.url))throw new Error("Invalid photo link");setLink({id:item.id,url:response.url,expires:Date.now()+response.expires_in*1000})}catch{if(g===generation.current)setError(t("Unable to get a secure photo link.","సురక్షిత ఫోటో లింక్ పొందలేకపోయాం."))}finally{if(g===generation.current)setBusy(false)}}}>{t("Get secure link","సురక్షిత లింక్ పొందండి")}</button>}
  </div>)}</div>
  {!resolved&&items&&items.length<5&&<><label className="rr-button rr-outline w-full cursor-pointer"><ImagePlus size={18}/>{t("Add photo","ఫోటో జోడించండి")}<input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" disabled={busy||!!pending} onChange={e=>{const f=e.target.files?.[0];if(f)void upload(f)}}/></label><p className="text-xs text-slate-600">{t("JPEG, PNG, WebP · 5 MB each · only tenancy participants can access.","JPEG, PNG, WebP · ఒక్కొక్కటి 5 MB · అద్దె ఒప్పందంలోని ఇరుపక్షాలకు మాత్రమే అందుబాటు.")}</p></>}
  {busy&&<p role="status" className="text-sm">{progress>0?t("Uploading or verifying","అప్‌లోడ్ లేదా నిర్ధారణ")+": "+progress+"%":t("Working…","ప్రాసెస్ అవుతోంది…")}</p>}
  {pending&&!busy&&<button type="button" className="rr-button rr-outline" onClick={async()=>{const id=pending,g=generation.current;setBusy(true);try{await confirm(id);if(g===generation.current){setPending(null);setError("");refresh(v=>v+1)}}catch{if(g===generation.current)setError(t("Confirmation failed. Try again.","నిర్ధారణ విఫలమైంది. మళ్లీ ప్రయత్నించండి."))}finally{if(g===generation.current)setBusy(false)}}}>{t("Retry confirmation","నిర్ధారణ మళ్లీ ప్రయత్నించండి")}</button>}
  {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
 </section>
}
