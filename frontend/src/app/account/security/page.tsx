"use client";
import {useState} from "react";
import {useRouter} from "next/navigation";
import {createClient} from "@/lib/supabase/client";
export default function SecurityPage(){
 const router=useRouter();
 const [factor,setFactor]=useState("");
 const [qr,setQr]=useState("");
 const [secret,setSecret]=useState("");
 const [code,setCode]=useState("");
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 async function prepare(){
  setBusy(true);setError("");
  try{
   const auth=createClient().auth;
   const {data,error}=await auth.mfa.listFactors();if(error)throw error;
   const existing=data.totp.find(f=>f.status==="verified");
   if(existing){setFactor(existing.id);return;}
   const result=await auth.mfa.enroll({factorType:"totp",friendlyName:"Rayachoti Rentals"});
   if(result.error)throw result.error;
   setFactor(result.data.id);setQr(result.data.totp.qr_code);setSecret(result.data.totp.secret);
  }catch(e){setError(e instanceof Error?e.message:"Unable to prepare MFA.");}finally{setBusy(false);}
 }
 async function verify(){
  setBusy(true);setError("");
  try{
   const {error}=await createClient().auth.mfa.challengeAndVerify({factorId:factor,code});
   if(error)throw error;
   setSecret("");setQr("");router.replace("/auth/callback");
  }catch(e){setError(e instanceof Error?e.message:"Verification failed.");}finally{setBusy(false);}
 }
 return <section className="mx-auto max-w-md rounded-3xl border bg-white p-6 space-y-4"><h1 className="text-xl font-bold">Account security</h1><p>Use your authenticator app to secure your account.</p>{!factor&&<button disabled={busy} onClick={prepare} className="bg-brand-700 text-white rounded-xl p-3">Set up or verify authenticator</button>}{qr&&<><img src={qr} alt="Authenticator enrollment QR code" className="w-48 h-48"/><p className="break-all text-sm">Manual setup key: {secret}</p></>}{factor&&<><label className="block">Authenticator code<input value={code} onChange={e=>setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" maxLength={6} className="block border rounded-lg p-2 w-full"/></label><button disabled={busy||!/^\d{6}$/.test(code)} onClick={verify} className="bg-brand-700 text-white rounded-xl p-3">Verify code</button></>}{error&&<p role="alert" className="text-red-700">{error}</p>}</section>;
}
