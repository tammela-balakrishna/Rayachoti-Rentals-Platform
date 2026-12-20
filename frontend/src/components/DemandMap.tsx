"use client";
import {useState} from "react";
import {useAppContext} from "./LanguageProvider";
import {clientApiFetch} from "@/lib/api";
import { visitOutline, visitInput } from "@/lib/visit-ui";
import {RAYACHOTI_NEIGHBORHOODS} from "@/lib/rayachoti";
import {isLocal,TOWN,type Point} from "./LocalRentalMap";

type Position=Point&{source:"public_listing_grid"|"geoapify"};
export type DemandArea={slug:string;demand:number|null;supply:number;map_position?:Position|null};
const KEY=process.env.NEXT_PUBLIC_GEOAPIFY_MAP_KEY||"";
const project=(p:Point,z:number)=>({x:(p.lon+180)/360*2**z,y:(1-Math.asinh(Math.tan(p.lat*Math.PI/180))/Math.PI)/2*2**z});
function viewport(points:Point[]){
  for(const z of [14,13,12]){
    const center=project(TOWN,z),x=Math.floor(center.x)-1,y=Math.floor(center.y)-1;
    if(z===12||points.every(p=>{const a=project(p,z);return a.x>=x+0.15&&a.x<=x+2.85&&a.y>=y+0.15&&a.y<=y+2.85;}))return {z,x,y};
  }
  throw new Error("Map bounds unavailable");
}
const color=(n:number|null)=>n===null?"bg-slate-500":n>=10?"bg-emerald-900":n>=5?"bg-emerald-600":n>0?"bg-amber-600":"bg-white text-slate-800";
export function DemandMap({areas,areaName}:{areas:DemandArea[];areaName:(slug:string)=>string}){
  const {lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;
  const [locations,setLocations]=useState<Record<string,Position>>({}),[slug,setSlug]=useState(""),[busy,setBusy]=useState(false),[notice,setNotice]=useState(""),[failed,setFailed]=useState(false),[selection,setSelection]=useState<string[]>([]);
  const curated=areas.filter(a=>RAYACHOTI_NEIGHBORHOODS.some(n=>n.slug===a.slug));
  const positions=curated.flatMap(a=>{const position=locations[a.slug]||a.map_position;return position&&isLocal(position)?[{...a,position}]:[];});
  const missing=curated.filter(a=>!positions.some(p=>p.slug===a.slug));
  const {z,x,y}=viewport(positions.map(p=>p.position));
  const groups=new Map<string,typeof positions>();
  for(const p of positions){const k=p.position.lat+":"+p.position.lon;groups.set(k,[...(groups.get(k)||[]),p]);}
  async function locate(){
    if(!slug||busy)return;setBusy(true);setNotice("");
    try{
      const result=await clientApiFetch<{position:Position|null}>("/api/v1/intelligence/locality-position/"+encodeURIComponent(slug),{cache:"no-store"});
      if(result.position&&isLocal(result.position)){setLocations(old=>({...old,[slug]:result.position!}));setSelection([slug]);setSlug("");}
      else setNotice(t("No confirmed map position. The locality remains in the demand list.","మ్యాప్ స్థానం నిర్ధారణ కాలేదు. ప్రాంతం జాబితాలో ఉంది."));
    }catch{setNotice(t("Map lookup unavailable. Try again later.","మ్యాప్ శోధన అందుబాటులో లేదు."));}finally{setBusy(false);}
  }
  const actual=!!KEY&&!failed;
  return <section className="rounded-2xl border bg-white p-4 space-y-3"><h2 className="font-bold text-lg">{t("Locality demand map","ప్రాంతాల డిమాండ్ మ్యాప్")}</h2><p className="text-sm text-slate-600">{t("Approximate points based on public listing areas or confirmed locality lookup. Colors show recorded rental requirements, not actual town-wide demand or boundaries.","పబ్లిక్ ఆస్తుల సుమారు ప్రాంతాలు లేదా నిర్ధారించిన ప్రాంతాలు. రంగులు నమోదైన అద్దె అవసరాలను చూపుతాయి.")}</p>
    <div className="grid gap-4 md:grid-cols-2"><div className="min-w-0 space-y-2"><div className="relative aspect-square overflow-hidden rounded-xl border bg-emerald-50" aria-label={t("Geographic locality demand map","భౌగోళిక డిమాండ్ మ్యాప్")}>
      {actual?<div aria-hidden="true" className="absolute inset-0 grid grid-cols-3 grid-rows-3">{Array.from({length:9},(_,i)=><img key={`${z}-${x}-${y}-${i}`} alt="" className="h-full w-full object-fill" src={`https://maps.geoapify.com/v1/tile/osm-bright/${z}/${x+i%3}/${y+Math.floor(i/3)}.png?apiKey=${encodeURIComponent(KEY)}`} onError={()=>setFailed(true)} referrerPolicy="strict-origin-when-cross-origin"/>)}</div>:<div className="absolute inset-0" aria-hidden="true" style={{backgroundImage:"linear-gradient(to right,#c3dfd2 1px,transparent 1px),linear-gradient(to bottom,#c3dfd2 1px,transparent 1px)",backgroundSize:"10% 10%"}}/>}
      {[...groups.entries()].map(([k,ps])=>{const p=project(ps[0].position,z),known=ps.map(v=>v.demand).filter((v):v is number=>v!==null),max=known.length?Math.max(...known):null;return <button type="button" key={k} aria-label={ps.map(v=>areaName(v.slug)).join(", ")} aria-pressed={ps.some(v=>selection.includes(v.slug))} onClick={()=>setSelection(ps.map(v=>v.slug))} style={{left:(p.x-x)/3*100+"%",top:(p.y-y)/3*100+"%"}} className={"absolute z-10 h-11 min-w-11 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white px-1 font-bold text-xs shadow focus-visible:ring-4 ring-amber-500 "+(max===0?"": "text-white")+" "+color(max)+(ps.some(v=>selection.includes(v.slug))?" ring-4":"")}>{ps.length>1?ps.length+" areas":max===null?"—":max}</button>;})}
      {!positions.length&&<div className="absolute inset-0 flex items-center justify-center p-6 text-center"><span className="rounded-lg bg-white/95 p-3 text-sm font-semibold">{t("No confirmed map positions yet","నిర్ధారించిన మ్యాప్ స్థానాలు లేవు")}</span></div>}
      <span className="absolute bottom-1 left-1 rounded bg-white/90 px-2 py-1 text-[10px]">{actual?"Geoapify · OpenStreetMap":t("Coordinate grid · not a street map","కోఆర్డినేట్ గ్రిడ్")}</span>
    </div>{actual&&<p className="text-xs text-slate-600">Map data © <a href="https://www.openstreetmap.org/copyright" className="underline">OpenStreetMap contributors</a> · <a href="https://www.geoapify.com/" className="underline">Geoapify</a></p>}
    <div className="flex flex-wrap gap-2 text-xs">{([["bg-white","0"],["bg-amber-600","3–4"],["bg-emerald-600","5–9"],["bg-emerald-900","10+"],["bg-slate-500",t("Suppressed","గోప్యం")]]).map(([c,label])=><span key={label} className="inline-flex items-center gap-1"><span className={"h-3 w-3 rounded-full border "+c}/>{label}</span>)}</div></div>
    <div className="min-w-0 space-y-3"><p className="text-sm font-semibold">{positions.length} / {curated.length} {t("localities mapped","మ్యాప్‌లో ప్రాంతాలు")}</p>
      {missing.length>0&&<div className="space-y-2"><label className="block text-sm font-medium">{t("Locate additional locality","మరో ప్రాంతాన్ని గుర్తించండి")}<select className={visitInput} value={slug} onChange={e=>setSlug(e.target.value)}><option value="">{t("Choose locality","ప్రాంతం ఎంచుకోండి")}</option>{missing.map(a=><option key={a.slug} value={a.slug}>{areaName(a.slug)}</option>)}</select></label><button type="button" className={visitOutline} disabled={!slug||busy} onClick={locate}>{busy?t("Locating…","గుర్తిస్తోంది…"):t("Locate on map","మ్యాప్‌లో గుర్తించండి")}</button></div>}
      {notice&&<p role="status" className="text-sm text-slate-600">{notice}</p>}{selection.length>0&&<div className="space-y-2" aria-live="polite">{positions.filter(p=>selection.includes(p.slug)).map(p=><article key={p.slug} className="rounded-lg border p-3"><h3 className="font-semibold">{areaName(p.slug)}</h3><p className="text-sm">{t("Recorded requirements","నమోదైన అవసరాలు")}: {p.demand===null?t("Suppressed","గోప్యం"):p.demand}</p><p className="text-sm">{t("Available listings","అందుబాటులో ఆస్తులు")}: {p.supply}</p><p className="text-xs text-slate-600">{p.position.source==="geoapify"?t("Locality lookup","ప్రాంత శోధన"):t("Public listing grid cell","పబ్లిక్ ఆస్తుల గ్రిడ్")}</p></article>)}</div>}
      <p className="text-xs text-slate-600">{t("All recorded localities, including those without coordinates, are listed below. Overlapping points are grouped; select a marker to see each locality separately.","కోఆర్డినేట్లు లేని ప్రాంతాలు కూడా దిగువ జాబితాలో ఉన్నాయి.")}</p>
    </div></div>
  </section>;
}
