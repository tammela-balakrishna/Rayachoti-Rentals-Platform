"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Mic, Search, MapPin } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { useAuth } from "@/components/AuthProvider";
import { clientApiFetch } from "@/lib/api";
import { LocalRentalMap, TOWN, isLocal, type MapRental, type Point } from "@/components/LocalRentalMap";
import { BHK_OPTIONS, formatINR, RAYACHOTI_NEIGHBORHOODS } from "@/lib/rayachoti";
import { visitButton, visitOutline, visitInput } from "@/lib/visit-ui";

type Filters={neighborhood?:string;bhk_type?:string;target_tenant?:string;furnishing?:string;max_rent?:number;min_rent?:number;verified_only?:boolean;amenity?:string[];q?:string};
type Place=Point&{label:string};
type Recognition={lang:string;interimResults:boolean;continuous:boolean;onresult:((e:{results:ArrayLike<ArrayLike<{transcript:string}>>})=>void)|null;onerror:(()=>void)|null;onend:(()=>void)|null;start:()=>void;stop:()=>void;abort:()=>void};
const API="/api/v1/discovery";

export default function DiscoveryPage(){
  const {lang}=useAppContext();const {user}=useAuth();const tr=(a:string,b:string)=>lang==="te"?b:a;const router=useRouter();
  const canAI=user?.role==="tenant"||user?.role==="landlord";
  const [query,setQuery]=useState("");const [intent,setIntent]=useState<{filters:Filters;source:string}|null>(null);
  const [aiBusy,setAiBusy]=useState(false);const [aiError,setAiError]=useState("");const [voiceLang,setVoiceLang]=useState(lang==="te"?"te-IN":"en-IN");const [listening,setListening]=useState(false);const [voiceSupported,setVoiceSupported]=useState(false);
  const rec=useRef<Recognition|null>(null);
  const [landmark,setLandmark]=useState("");const [places,setPlaces]=useState<Place[]>([]);const [geoMsg,setGeoMsg]=useState("");const [geoBusy,setGeoBusy]=useState(false);
  const [point,setPoint]=useState<Point>(TOWN);const [latitude,setLatitude]=useState(String(TOWN.lat));const [longitude,setLongitude]=useState(String(TOWN.lon));
  const [upcoming,setUpcoming]=useState("");const [colony,setColony]=useState("");
  useEffect(()=>{const params=new URLSearchParams(window.location.search);const days=params.get("upcoming_days");if(days&&["7","15","30","60"].includes(days))setUpcoming(days);const locality=params.get("neighborhood");if(locality)setColony(locality);const type=params.get("bhk_type");if(type&&BHK_OPTIONS.some(v=>v===type))setKind(type);const max=params.get("max_rent");if(max&&/^\d+$/.test(max))setBudget(max);},[]);
  const [radius,setRadius]=useState("2");const [budget,setBudget]=useState("");const [kind,setKind]=useState("");
  const [mapResult,setMapResult]=useState<{items:MapRental[];truncated:boolean}|null>(null);const [mapBusy,setMapBusy]=useState(false);const [mapError,setMapError]=useState("");const [selected,setSelected]=useState<string[]>([]);
  useEffect(()=>{const w=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};setVoiceSupported(Boolean(w.SpeechRecognition||w.webkitSpeechRecognition));return()=>rec.current?.abort();},[]);
  const pick=(p:Point)=>{setPoint(p);setLatitude(p.lat.toFixed(4));setLongitude(p.lon.toFixed(4));setMapResult(null);setSelected([]);};
  const voice=()=>{
    if(listening){rec.current?.stop();return;}
    const w=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};const C=w.SpeechRecognition||w.webkitSpeechRecognition;if(!C)return;
    setAiError("");const r=new C();rec.current=r;r.lang=voiceLang;r.continuous=false;r.interimResults=false;
    r.onresult=e=>{let q="";for(let i=0;i<e.results.length;i++)q+=e.results[i][0].transcript+" ";setQuery(q.trim().slice(0,240));setIntent(null);};
    r.onerror=()=>{setAiError(tr("Voice recognition failed. Type your search instead.","వాయిస్ పనిచేయలేదు. టైప్ చేసి శోధించండి."));setListening(false);};
    r.onend=()=>setListening(false);
    try{r.start();setListening(true);}catch{setListening(false);setAiError(tr("Microphone unavailable.","మైక్రోఫోన్ అందుబాటులో లేదు."));}
  };
  const searchLink=(filters:Filters)=>{const params=new URLSearchParams();for(const [key,value] of Object.entries(filters)){if(value!==undefined&&value!==null&&value!==false){if(Array.isArray(value))value.forEach(v=>params.append(key,v));else params.set(key,String(value));}}return "/?"+params.toString()+"#listings-grid";};
  const runAI=async()=>{if(!query.trim()||aiBusy)return;setAiBusy(true);setAiError("");setIntent(null);
    try{if(!canAI){router.push(searchLink({q:query.trim().slice(0,120)}));return;}const r=await clientApiFetch<{filters:Filters;source:string}>(API+"/interpret",{method:"POST",body:JSON.stringify({query:query.trim()})});setIntent(r);}
    catch{setIntent({source:"basic",filters:{q:query.trim().slice(0,120)}});}finally{setAiBusy(false);}};
  const locate=async()=>{setGeoBusy(true);setPlaces([]);setGeoMsg("");try{const r=await clientApiFetch<{items:Place[];source:string}>(API+"/landmarks?q="+encodeURIComponent(landmark.trim()));setPlaces(r.items||[]);if(!r.items?.length)setGeoMsg(tr("No local coordinates found. Choose a point on the map or use text search.","స్థానిక కోఆర్డినేట్లు దొరకలేదు. మ్యాప్ లేదా టెక్స్ట్ శోధన ఉపయోగించండి."));}catch{setGeoMsg(tr("Landmark lookup unavailable. Text search still works.","గుర్తు శోధన అందుబాటులో లేదు. టెక్స్ట్ శోధన ఉపయోగించండి."));}finally{setGeoBusy(false);}};
  const searchMap=async()=>{const p={lat:Number(latitude),lon:Number(longitude)};if(!latitude.trim()||!longitude.trim()||!isLocal(p)){setMapError(tr("Select a location inside Rayachoti.","రాయచోటి పరిధిలో ప్రాంతం ఎంచుకోండి."));return;}setPoint(p);setMapBusy(true);setMapError("");setSelected([]);setMapResult(null);
    try{const q=new URLSearchParams({lat:String(p.lat),lon:String(p.lon),radius_km:radius});if(upcoming)q.set("upcoming_days",upcoming);if(colony)q.set("neighborhood",colony);if(kind)q.set("bhk_type",kind);if(budget)q.set("max_rent",budget);setMapResult(await clientApiFetch(API+"/nearby?"+q.toString(),{cache:"no-store"}));}catch(e){setMapError(e instanceof Error?e.message:tr("Map search failed.","మ్యాప్ శోధన విఫలమైంది."));}finally{setMapBusy(false);}};
  const queryLabels:Record<string,string>={neighborhood:tr("Locality","ప్రాంతం"),bhk_type:tr("Rental type","అద్దె రకం"),target_tenant:tr("Tenant","అద్దెదారు"),furnishing:tr("Furnishing","ఫర్నిచర్"),max_rent:tr("Maximum rent","గరిష్ఠ అద్దె"),min_rent:tr("Minimum rent","కనిష్ఠ అద్దె"),verified_only:tr("Verified only","ధృవీకరించినవి"),amenity:tr("Amenities","సౌకర్యాలు"),q:tr("Keywords","పదాలు")};
  return <div className="space-y-5">
    <h1 className="text-2xl font-extrabold text-emerald-950 sm:text-3xl">{tr("Find rentals your way","మీకు నచ్చిన విధంగా అద్దెలను వెతకండి")}</h1>
    <Link href="/assistant" className={visitButton}>{tr("Ask the rental assistant","అద్దె సహాయకుడిని అడగండి")}</Link>
    <section className="space-y-4 rounded-3xl border bg-white p-4 sm:p-6">
      <h2 className="flex items-center gap-2 text-lg font-bold"><Search className="h-5 w-5 text-emerald-700"/>{tr("Smart search · English and Telugu","స్మార్ట్ శోధన · తెలుగు మరియు ఇంగ్లీష్")}</h2>
      <p className="text-xs text-slate-600">{tr("Smart search may send your typed query to Gemini. Do not enter phone numbers, passwords or private addresses.","స్మార్ట్ శోధన మీ పదాలను Geminiకి పంపవచ్చు. ఫోన్ నంబర్లు, పాస్‌వర్డ్‌లు లేదా వ్యక్తిగత చిరునామాలు నమోదు చేయవద్దు.")}</p>
      <form className="space-y-3" onSubmit={e=>{e.preventDefault();void runAI();}}>
        <label className="block text-sm font-semibold">{tr("Describe your rental","మీ అద్దె అవసరం వివరించండి")}<textarea aria-label={tr("Describe your rental","మీ అద్దె అవసరం వివరించండి")} maxLength={240} rows={3} required className={visitInput} value={query} onChange={e=>{setQuery(e.target.value);setIntent(null);}} placeholder={tr("2BHK in Masapeta under ₹8,000","మాసాపేటలో 2BHK ₹8000 లోపు")}/></label>
        {voiceSupported&&<div className="flex flex-wrap items-center gap-2"><select aria-label={tr("Voice language","వాయిస్ భాష")} className={visitInput+" sm:w-auto"} value={voiceLang} onChange={e=>setVoiceLang(e.target.value)}><option value="te-IN">తెలుగు</option><option value="en-IN">English (India)</option></select><button type="button" className={visitOutline} onClick={voice}><Mic className="mr-1 h-4 w-4"/>{listening?tr("Stop listening","వినడం ఆపండి"):tr("Speak search","వాయిస్ శోధన")}</button><span className="text-xs text-slate-600">{tr("Your browser may process speech using its provider.","మీ బ్రౌజర్ వాయిస్‌ను తన సేవ ద్వారా ప్రాసెస్ చేయవచ్చు.")}</span></div>}
        {!voiceSupported&&<p className="text-xs text-slate-600">{tr("Voice input is not supported here. Type your request.","వాయిస్ అందుబాటులో లేదు. టైప్ చేయండి.")}</p>}
        <div className="flex flex-wrap gap-2"><button className={visitButton} disabled={aiBusy||!query.trim()}>{aiBusy?tr("Interpreting…","అర్థం చేసుకుంటోంది…"):canAI?tr("Interpret search","శోధన అర్థం చేసుకోండి"):tr("Search keywords","పదాలతో శోధించండి")}</button>{!canAI&&<Link className={visitOutline} href="/login?next=%2Fdiscover">{tr("Sign in for smart search","స్మార్ట్ శోధనకు లాగిన్ చేయండి")}</Link>}</div>
      </form>
      {aiError&&<p className="text-sm text-red-700" role="alert">{aiError}</p>}
      {intent&&<div className="space-y-3 rounded-xl border bg-emerald-50 p-3"><p className="font-semibold">{intent.source==="gemini"?tr("AI interpreted filters","AI అర్థం చేసుకున్న ఫిల్టర్లు"):tr("Basic search fallback","సాధారణ శోధన")}</p><p className="text-sm">{tr("Review these filters. Only real listings from the database will be shown; interpretation may miss details.","ఈ ఫిల్టర్లు పరిశీలించండి. డేటాబేస్‌లోని నిజమైన ఆస్తులు మాత్రమే కనిపిస్తాయి.")}</p><div className="flex flex-wrap gap-2">{Object.entries(intent.filters).map(([k,v])=><span key={k} className="break-words rounded-lg bg-white px-2 py-1 text-xs font-semibold">{queryLabels[k]||k}: {Array.isArray(v)?v.join(", "):typeof v==="boolean"?tr("Yes","అవును"):k==="neighborhood"?(RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===v)?.[lang==="te"?"nameTe":"nameEn"]||String(v)):String(v)}</span>)}</div><Link href={searchLink(intent.filters)} className={visitButton}>{tr("Show matching rentals","సరిపోయే ఆస్తులు చూడండి")}</Link></div>}
    </section>
    <section className="space-y-4 rounded-3xl border bg-white p-4 sm:p-6">
      <h2 className="flex items-center gap-2 text-lg font-bold"><MapPin className="h-5 w-5 text-emerald-700"/>{tr("Search near a landmark","స్థానిక గుర్తు దగ్గర శోధన")}</h2>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e=>{e.preventDefault();void locate();}}><label className="min-w-0 flex-1 text-sm font-semibold">{tr("Landmark or locality","గుర్తు లేదా ప్రాంతం")}<input aria-label={tr("Landmark or locality","గుర్తు లేదా ప్రాంతం")} className={visitInput} maxLength={100} value={landmark} onChange={e=>setLandmark(e.target.value)} placeholder="RTC Bus Stand"/></label>{canAI&&<button disabled={geoBusy||landmark.trim().length<2} className={visitButton}>{geoBusy?tr("Looking up…","వెతుకుతోంది…"):tr("Find landmark","గుర్తు వెతకండి")}</button>}{landmark.trim()&&<Link className={visitOutline} href={searchLink({q:landmark.trim()})}>{tr("Text search","పదాలతో శోధన")}</Link>}</form>
      {geoMsg&&<p role="status" className="text-sm text-slate-600">{geoMsg}</p>}{places.map((p,i)=><button type="button" key={i} className={visitOutline+" w-full break-words text-left"} onClick={()=>{pick(p);setPlaces([]);setGeoMsg(p.label);}}>{p.label}</button>)}
      <div className="grid gap-4 lg:grid-cols-2">
        <LocalRentalMap point={point} radius={Number(radius)} pins={mapResult?.items||[]} onPick={pick} onGroup={ids=>setSelected(ids)}/>
        <div className="space-y-3 min-w-0"><p className="text-sm text-slate-600">{tr("Select a map center or enter coordinates. Pins represent approximate areas, not exact rental addresses. Rentals without a map location appear in ordinary search only.","మ్యాప్ కేంద్రాన్ని ఎంచుకోండి. పిన్లు ఖచ్చితమైన చిరునామాలు కాదు, సుమారు ప్రాంతాలు మాత్రమే.")}</p>
          <form className="space-y-3" onSubmit={e=>{e.preventDefault();void searchMap();}}>
            <div className="grid grid-cols-2 gap-2"><label className="min-w-0 text-sm font-semibold">{tr("Latitude","అక్షాంశం")}<input aria-label={tr("Latitude","అక్షాంశం")} className={visitInput} type="text" inputMode="decimal" value={latitude} onChange={e=>setLatitude(e.target.value)}/></label><label className="min-w-0 text-sm font-semibold">{tr("Longitude","రేఖాంశం")}<input aria-label={tr("Longitude","రేఖాంశం")} className={visitInput} type="text" inputMode="decimal" value={longitude} onChange={e=>setLongitude(e.target.value)}/></label></div>
            <label className="block text-sm font-semibold">{tr("Search radius (approximate)","శోధన పరిధి (సుమారు)")}<select aria-label={tr("Search radius (approximate)","శోధన పరిధి (సుమారు)")} className={visitInput} value={radius} onChange={e=>{setRadius(e.target.value);setMapResult(null);}}>{[1,2,3,5].map(r=><option key={r} value={r}>{r} km</option>)}</select></label>
            <label className="block text-sm font-semibold">{tr("Availability","అందుబాటు")}<select className={visitInput} value={upcoming} onChange={e=>{setUpcoming(e.target.value);setMapResult(null);}}><option value="">{tr("Available now","ఇప్పుడు అందుబాటులో")}</option>{[7,15,30,60].map(d=><option key={d} value={d}>{tr("Upcoming within","రాబోయే")} {d} {tr("days","రోజులు")}</option>)}</select></label>
            <label className="block text-sm font-semibold">{tr("Locality","ప్రాంతం")}<select className={visitInput} value={colony} onChange={e=>{setColony(e.target.value);setMapResult(null);}}><option value="">{tr("Any locality","ఏ ప్రాంతమైనా")}</option>{RAYACHOTI_NEIGHBORHOODS.map(a=><option key={a.slug} value={a.slug}>{lang==="te"?a.nameTe:a.nameEn}</option>)}</select></label>
            <label className="block text-sm font-semibold">{tr("Rental type","అద్దె రకం")}<select aria-label={tr("Rental type","అద్దె రకం")} className={visitInput} value={kind} onChange={e=>{setKind(e.target.value);setMapResult(null);}}><option value="">{tr("All types","అన్ని రకాలు")}</option>{BHK_OPTIONS.map(b=><option key={b}>{b}</option>)}</select></label>
            <label className="block text-sm font-semibold">{tr("Maximum rent (₹)","గరిష్ఠ అద్దె (₹)")}<input className={visitInput} type="number" min={1} max={500000} value={budget} onChange={e=>{setBudget(e.target.value);setMapResult(null);}}/></label>
            <button className={visitButton} disabled={mapBusy}>{mapBusy?tr("Searching…","వెతుకుతోంది…"):tr("Find nearby rentals","దగ్గరలో అద్దె ఆస్తులు వెతకండి")}</button>
          </form>{mapError&&<p role="alert" className="text-sm text-red-700">{mapError}</p>}
        </div>
      </div>
      {mapResult&&<div className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-bold">{mapResult.items.length} {tr("approximate-area matches","సుమారు ప్రాంతంలో ఫలితాలు")}</h3>{selected.length>0&&<button className={visitOutline} onClick={()=>setSelected([])}>{tr("Show all results","అన్ని ఫలితాలు చూడండి")}</button>}</div>{mapResult.truncated&&<p>{tr("Narrow the radius to see more precise results.","మరింత నిర్దిష్ట ఫలితాల కోసం పరిధి తగ్గించండి.")}</p>}{mapResult.items.filter(p=>!selected.length||selected.includes(p.id)).map(p=><article key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3"><div className="min-w-0"><h4 className="break-words font-semibold">{p.title}</h4><p className="text-sm text-slate-600">{p.neighborhood} · {p.bhk_type} · {formatINR(p.rent_amount)}/mo</p><p className="text-xs font-medium text-emerald-800">{p.availability_state==="upcoming"?tr("Expected from","అంచనా తేదీ")+": "+p.available_from:tr("Confirmed available","అందుబాటు నిర్ధారించబడింది")}</p></div><Link className={visitOutline} href={"/properties/"+p.slug}>{tr("View rental","ఆస్తి చూడండి")}</Link></article>)}{mapResult.items.length===0&&<p className="text-sm">{tr("No mapped rentals found. Try regular search.","మ్యాప్‌లో ఆస్తులు దొరకలేదు. సాధారణ శోధన ప్రయత్నించండి.")} <Link className="underline text-emerald-800" href="/">{tr("Browse rentals","ఆస్తులు చూడండి")}</Link></p>}</div>}
    </section>
  </div>;
}
