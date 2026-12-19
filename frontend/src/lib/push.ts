/** Optional Firebase CDN SDK. Only public web credentials are used here. */
import { clientApiFetch } from "./api";
const config={
  apiKey:process.env.NEXT_PUBLIC_FIREBASE_API_KEY||"",
  projectId:process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID||"",
  messagingSenderId:process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID||"",
  appId:process.env.NEXT_PUBLIC_FIREBASE_APP_ID||"",
};
const vapid=process.env.NEXT_PUBLIC_FIREBASE_VAPID_KEY||"";
const KEY="rr_push_device";
export const pushConfigured=Boolean(vapid&&Object.values(config).every(Boolean));
type FirebaseApp=unknown;
type Messaging=unknown;
async function sdk(){
  // Pinned, official Firebase-hosted modules; no SDK downloaded until opt-in.
  const appUrl:string="https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js";
  const msgUrl:string="https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging.js";
  const app=await import(/* webpackIgnore: true */ appUrl) as {
    initializeApp:(c:typeof config,name:string)=>FirebaseApp;getApps:()=>{name:string}[];getApp:(n:string)=>FirebaseApp
  };
  const msg=await import(/* webpackIgnore: true */ msgUrl) as {
    isSupported:()=>Promise<boolean>;getMessaging:(a:FirebaseApp)=>Messaging;
    getToken:(m:Messaging,o:{vapidKey:string;serviceWorkerRegistration:ServiceWorkerRegistration})=>Promise<string>;
    deleteToken:(m:Messaging)=>Promise<boolean>;onMessage:(m:Messaging,c:()=>void)=>()=>void
  };
  if(!await msg.isSupported())throw new Error("Browser push is not supported here.");
  return {msg,messaging:msg.getMessaging(app.getApps().some(a=>a.name==="rayachoti-push")?app.getApp("rayachoti-push"):app.initializeApp(config,"rayachoti-push"))};
}
export function currentPushDevice():string|null{
  try{return localStorage.getItem(KEY);}catch{return null;}
}
export async function enablePush(){
  if(!pushConfigured||!window.isSecureContext||!("serviceWorker" in navigator)||!("Notification" in window))throw new Error("Browser push is unavailable on this device.");
  if(await Notification.requestPermission()!=="granted")throw new Error("Notification permission was not granted.");
  const {msg,messaging}=await sdk();
  const worker=await navigator.serviceWorker.register("/firebase-messaging-sw.js?"+new URLSearchParams(config),{scope:"/"});
  await navigator.serviceWorker.ready;
  const token=await msg.getToken(messaging,{vapidKey:vapid,serviceWorkerRegistration:worker});
  if(!token)throw new Error("No push registration was returned.");
  try{
    await clientApiFetch("/api/v1/notifications/devices",{method:"PUT",body:JSON.stringify({token})});
  }catch(e){await msg.deleteToken(messaging).catch(()=>{});throw e;}
  localStorage.setItem(KEY,token);
  msg.onMessage(messaging,()=>window.dispatchEvent(new Event("rr-notification")));
}
export async function disablePush(){
  const token=currentPushDevice();
  if(token)await clientApiFetch("/api/v1/notifications/devices",{method:"DELETE",body:JSON.stringify({token}),signal:AbortSignal.timeout(5000)});
  localStorage.removeItem(KEY);
  if(pushConfigured&&token){
    try{const {msg,messaging}=await sdk();await msg.deleteToken(messaging);}catch{/* Server registration already removed. */}
  }
}
export async function clearPushForLogout(){
  const token=currentPushDevice();
  if(!token)return;
  try{await clientApiFetch("/api/v1/notifications/devices",{method:"DELETE",body:JSON.stringify({token}),signal:AbortSignal.timeout(2500)});}catch{/* No private push content; sign-out must still work. */}
  localStorage.removeItem(KEY);
  if("serviceWorker" in navigator){
    try{
      const regs=await navigator.serviceWorker.getRegistrations();
      await Promise.all(regs.filter(r=>r.active?.scriptURL.includes("/firebase-messaging-sw.js")||r.installing?.scriptURL.includes("/firebase-messaging-sw.js")||r.waiting?.scriptURL.includes("/firebase-messaging-sw.js")).map(async r=>{
        await r.pushManager.getSubscription().then(s=>s?.unsubscribe()).catch(()=>{});
        await r.unregister();
      }));
    }catch{/* best effort */}
  }
}
