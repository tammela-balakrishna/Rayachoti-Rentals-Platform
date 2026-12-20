"use client";
import {useEffect} from "react";
import {recordRecent} from "./RecentlyViewed";
import {getApiBaseUrl} from "@/lib/api";
export function PropertyViewTracker({id,title}:{id:string;title:string}) {
  useEffect(()=>{
    recordRecent(id,title);
    const key="rr_view_"+id;
    try {
      if (Date.now()-Number(sessionStorage.getItem(key)||0)<30*60*1000) return;
      sessionStorage.setItem(key,String(Date.now()));
      void fetch(`${getApiBaseUrl()}/api/v1/properties/${encodeURIComponent(id)}?track_view=true`,{cache:"no-store"}).then(res=>{if(!res.ok) sessionStorage.removeItem(key)}).catch(()=>sessionStorage.removeItem(key));
    } catch { /* Browsing still works if storage is unavailable. */ }
  },[id,title]);
  return null;
}
