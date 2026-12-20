"use client";
import { useEffect, useState } from "react";
import { MapPin } from "lucide-react";
import { useAppContext } from "./LanguageProvider";
import { visitOutline } from "./VisitScheduling";
export type Point={lat:number;lon:number};
export const TOWN={lat:14.06,lon:78.75};
const KEY=process.env.NEXT_PUBLIC_GEOAPIFY_MAP_KEY||"";
const Z=12, TILE=256, GRID=3, SIZE=TILE*GRID, WORLD=TILE*2**Z;
const rad=(v:number)=>v*Math.PI/180;
function project(p:Point){return {x:(p.lon+180)/360*WORLD,y:(1-Math.asinh(Math.tan(rad(p.lat)))/Math.PI)/2*WORLD};}
function unproject(x:number,y:number):Point{return {lon:x/WORLD*360-180,lat:Math.atan(Math.sinh(Math.PI*(1-2*y/WORLD)))*180/Math.PI};}
const center=project(TOWN);
const tileX=Math.floor(center.x/TILE)-1,tileY=Math.floor(center.y/TILE)-1;
const originX=tileX*TILE,originY=tileY*TILE;
function position(p:Point){const a=project(p);return {left:(a.x-originX)/SIZE*100+"%",top:(a.y-originY)/SIZE*100+"%"};}
export function isLocal(p:Point){return Number.isFinite(p.lat)&&Number.isFinite(p.lon)&&p.lat>=13.99&&p.lat<=14.13&&p.lon>=78.67&&p.lon<=78.84;}
export function approximate(p:Point){return {lat:Math.round(p.lat*100)/100,lon:Math.round(p.lon*100)/100};}
export type MapRental={id:string;slug:string;title:string;rent_amount:number;neighborhood:string;bhk_type:string;lat:number;lon:number;availability_state?:"available_now"|"upcoming";available_from?:string|null;availability_confirmed_at?:string|null};

export function LocalRentalMap({point,onPick,pins=[],radius=0,onGroup,readOnly=false}:{
  point:Point|null;onPick:(p:Point)=>void;pins?:MapRental[];radius?:number;onGroup?:(ids:string[])=>void;readOnly?:boolean
}){
  const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  const [failed,setFailed]=useState(false);const actual=!!KEY&&!failed;
  const groups=new Map<string,MapRental[]>();
  for(const p of pins){const key=p.lat+":"+p.lon;groups.set(key,[...(groups.get(key)||[]),p]);}
  const radiusPct=radius>0?radius/(Math.cos(rad(TOWN.lat))*40075/WORLD*SIZE)*100:0;
  return <div className="space-y-2 min-w-0">
    <div className="relative aspect-square w-full overflow-hidden rounded-2xl border bg-emerald-50" onClick={e=>{
      if(readOnly)return;
      const box=e.currentTarget.getBoundingClientRect();const p=unproject(originX+(e.clientX-box.left)/box.width*SIZE,originY+(e.clientY-box.top)/box.height*SIZE);
      if(isLocal(p))onPick(p);
    }}>
      {actual?<div className="absolute inset-0 grid grid-cols-3 grid-rows-3" aria-hidden="true">
        {Array.from({length:GRID*GRID},(_,i)=><img key={i} alt="" className="h-full w-full object-fill" src={"https://maps.geoapify.com/v1/tile/osm-bright/"+Z+"/"+(tileX+i%GRID)+"/"+(tileY+Math.floor(i/GRID))+".png?apiKey="+encodeURIComponent(KEY)} onError={()=>setFailed(true)} draggable={false} referrerPolicy="strict-origin-when-cross-origin"/>)}
      </div>:<div aria-hidden="true" className="absolute inset-0" style={{backgroundImage:"linear-gradient(to right,#a7d5c2 1px,transparent 1px),linear-gradient(to bottom,#a7d5c2 1px,transparent 1px)",backgroundSize:"10% 10%"}}><span className="absolute left-1/2 top-[45%] -translate-x-1/2 rounded bg-white/90 px-2 py-1 text-xs font-bold text-emerald-900">Rayachoti</span></div>}
      {point&&radiusPct>0&&<span aria-hidden="true" style={{...position(point),width:radiusPct*2+"%",height:radiusPct*2+"%"}} className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-emerald-700 bg-emerald-400/20"/>}
      {point&&<span aria-label={tr("Selected search center","ఎంచుకున్న కేంద్రం")} style={position(point)} className="pointer-events-none absolute -translate-x-1/2 -translate-y-full text-blue-700"><MapPin className="h-7 w-7 fill-white"/></span>}
      {[...groups.entries()].map(([k,ps])=><button key={k} type="button" aria-label={tr("Show rentals in approximate area","సుమారు ప్రాంతంలోని అద్దెలు చూడండి")+" ("+ps.length+")"} style={position(ps[0])} disabled={readOnly} onClick={e=>{e.stopPropagation();onGroup?.(ps.map(p=>p.id));}} className="absolute z-10 flex h-11 min-w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-emerald-800 px-2 text-xs font-extrabold text-white shadow focus-visible:ring-4 focus-visible:ring-amber-500">{ps.length}</button>)}
      <div className="pointer-events-none absolute bottom-2 left-2 rounded bg-white/90 px-2 py-1 text-[10px] font-medium">{actual?"Geoapify · OpenStreetMap":tr("Coordinate grid · approximate only","కోఆర్డినేట్ గ్రిడ్ · సుమారు మాత్రమే")}</div>
    </div>
    {actual?<p className="text-[11px] text-slate-600">Map data © <a className="underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> · <a className="underline" href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a></p>:<p className="text-xs text-slate-600">{tr("Street map unavailable. Use a landmark result or the coordinates below; this grid is not a street map.","వీధి మ్యాప్ అందుబాటులో లేదు. గుర్తు లేదా దిగువ కోఆర్డినేట్లు ఉపయోగించండి.")}</p>}
  </div>;
}

export function RentalLocationPicker({point,onChange}:{point:Point|null;onChange:(p:Point|null)=>void}){
  const {lang}=useAppContext();const tr=(a:string,b:string)=>lang==="te"?b:a;
  const [draftLat,setDraftLat]=useState(point?.lat.toString()||"");const [draftLon,setDraftLon]=useState(point?.lon.toString()||"");
  const [error,setError]=useState("");
  const [open,setOpen]=useState(false);
  useEffect(()=>{setDraftLat(point?.lat.toString()||"");setDraftLon(point?.lon.toString()||"");},[point]);
  const pick=(p:Point)=>{const cell=approximate(p);onChange(cell);setDraftLat(String(cell.lat));setDraftLon(String(cell.lon));setError("");};
  return <details onToggle={e=>setOpen(e.currentTarget.open)} className="rounded-xl border bg-white p-3">
    <summary className="cursor-pointer text-sm font-bold text-emerald-900">{tr("Add approximate map location (optional)","సుమారు మ్యాప్ ప్రాంతం జోడించండి (ఐచ్ఛికం)")}</summary>
    <div className="mt-3 space-y-3"><p className="text-xs text-slate-600">{tr("Choose an approximate rental area, not the exact house. Only an approximately 1 km grid cell is searchable.","ఖచ్చితమైన ఇంటి చిరునామా కాకుండా సుమారు ప్రాంతాన్ని ఎంచుకోండి.")}</p>
      {open&&<LocalRentalMap point={point} onPick={pick}/>}
      <div className="grid grid-cols-2 gap-2"><label className="text-xs font-semibold">{tr("Latitude","అక్షాంశం")}<input className="w-full min-w-0 rounded-lg border p-2" type="text" inputMode="decimal" value={draftLat} onChange={e=>setDraftLat(e.target.value)}/></label><label className="text-xs font-semibold">{tr("Longitude","రేఖాంశం")}<input className="w-full min-w-0 rounded-lg border p-2" type="text" inputMode="decimal" value={draftLon} onChange={e=>setDraftLon(e.target.value)}/></label></div>
      <div className="flex flex-wrap gap-2"><button type="button" className={visitOutline} onClick={()=>{const p={lat:Number(draftLat),lon:Number(draftLon)};if(!draftLat.trim()||!draftLon.trim()||!isLocal(p)){setError(tr("Choose coordinates within Rayachoti.","రాయచోటి పరిధిలో ప్రాంతం ఎంచుకోండి."));return;}pick(p);}}>{tr("Set area","ప్రాంతం సెట్ చేయండి")}</button><button type="button" className={visitOutline} onClick={()=>{onChange(null);setDraftLat("");setDraftLon("");setError("");}}>{tr("Remove map location","మ్యాప్ ప్రాంతం తొలగించండి")}</button></div>
      {error&&<p role="alert" className="text-sm text-red-700">{error}</p>}
      {point&&<p role="status" className="text-xs text-emerald-800">{tr("Area selected","ప్రాంతం ఎంచుకున్నారు")}: {point.lat.toFixed(2)}, {point.lon.toFixed(2)}</p>}
    </div>
  </details>;
}
