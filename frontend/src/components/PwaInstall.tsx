"use client";
import {useState,useEffect} from "react";
import {useAppContext} from "./LanguageProvider";
type InstallEvent=Event&{prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>};
export function PwaInstall(){
 const {lang}=useAppContext();const t=(en:string,te:string)=>lang==="te"?te:en;
 const [install,setInstall]=useState<InstallEvent|null>(null),[ready,setReady]=useState(false);
 useEffect(()=>{
  // A configured FCM registration already uses the same worker. Never replace it.
  if(window.isSecureContext&&"serviceWorker" in navigator&&process.env.NODE_ENV==="production"){
   void navigator.serviceWorker.getRegistration("/").then(reg=>{if(!reg)return navigator.serviceWorker.register("/firebase-messaging-sw.js",{scope:"/"});return reg;}).catch(()=>{});
  }
  const prompt=(e:Event)=>{e.preventDefault();setInstall(e as InstallEvent);};
  const done=()=>{setInstall(null);setReady(false);};
  setReady(!window.matchMedia("(display-mode: standalone)").matches);
  window.addEventListener("beforeinstallprompt",prompt);window.addEventListener("appinstalled",done);
  return()=>{window.removeEventListener("beforeinstallprompt",prompt);window.removeEventListener("appinstalled",done);};
 },[]);
 if(!ready||!install)return null;
 return <button type="button" className="mt-3 min-h-11 rounded-xl border border-white/50 px-3 text-sm font-semibold text-white" onClick={async()=>{try{await install.prompt();await install.userChoice;}finally{setInstall(null);}}}>{t("Install Rayachoti Rentals","రాయచోటి రెంటల్స్ ఇన్‌స్టాల్ చేయండి")}</button>;
}
