"use client";
import {useEffect,useRef,useState,type FormEvent} from "react";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {createClient} from "@/lib/supabase/client";
import {useAuth} from "@/components/AuthProvider";
export default function ResetPassword(){
 const router=useRouter();
 const {logout}=useAuth();
 const started=useRef(false);
 const [ready,setReady]=useState(false);
 const [busy,setBusy]=useState(true);
 const [password,setPassword]=useState("");
 const [confirm,setConfirm]=useState("");
 const [error,setError]=useState("");
 useEffect(()=>{
  if(started.current)return;started.current=true;
  void(async()=>{
   try{
    const supabase=createClient();
    const params=new URLSearchParams(location.search);
    const code=params.get("code");
    const hash=params.get("token_hash");
    history.replaceState(null,"",location.pathname);
    if(code){
     const {data,error}=await supabase.auth.exchangeCodeForSession(code);
     if(error||!data.session)throw new Error("Invalid or expired reset link.");
    }else if(hash&&params.get("type")==="recovery"){
     const {data,error}=await supabase.auth.verifyOtp({token_hash:hash,type:"recovery"});
     if(error||!data.session)throw new Error("Invalid or expired reset link.");
    }else throw new Error("Request a new password reset link.");
    setReady(true);
   }catch{setError("Invalid or expired reset link. Request a new one.");}
   finally{setBusy(false);}
  })();
 },[]);
 async function submit(e:FormEvent){
  e.preventDefault();if(!ready)return;
  if(password!==confirm){setError("Passwords do not match.");return;}
  setBusy(true);setError("");
  try{
   const supabase=createClient();
   const {error}=await supabase.auth.updateUser({password});
   if(error)throw error;
   setReady(false);setPassword("");setConfirm("");
   const {error:signOutError}=await supabase.auth.signOut({scope:"global"});
   logout();
   if(signOutError){setError("Password updated. Session revocation failed; please sign out and sign in again.");return;}
   router.replace("/login");
  }catch(e){setError(e instanceof Error?e.message:"Unable to reset password.");}
  finally{setBusy(false);}
 }
 return <section className="mx-auto max-w-md rounded-3xl border bg-white p-8 my-10 space-y-5"><h1 className="text-2xl font-bold">Reset password</h1>{busy&&!ready&&<p>Verifying reset link…</p>}{error&&<p role="alert" className="text-red-700">{error}</p>}{ready&&<form onSubmit={submit} className="space-y-4"><label className="block">New password<input type="password" minLength={8} required autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)} className="block w-full border rounded-xl p-3"/></label><label className="block">Confirm password<input type="password" minLength={8} required autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)} className="block w-full border rounded-xl p-3"/></label><button disabled={busy} className="w-full bg-brand-700 text-white rounded-xl p-3">Update password</button></form>}<Link href="/forgot-password" className="block text-brand-700 underline">Request a new link</Link><Link href="/login" className="block text-brand-700 underline">Back to login</Link></section>;
}
