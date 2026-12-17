"use client";
import {useState,type FormEvent} from "react";
import Link from "next/link";
import {createClient} from "@/lib/supabase/client";
export default function ForgotPassword(){
 const [email,setEmail]=useState("");
 const [busy,setBusy]=useState(false);
 const [sent,setSent]=useState(false);
 const [error,setError]=useState("");
 async function submit(e:FormEvent){
  e.preventDefault();setBusy(true);setError("");
  try{
   const {error}=await createClient().auth.resetPasswordForEmail(email.trim(),{redirectTo:location.origin+"/reset-password"});
   if(error)throw error;
   setSent(true);
  }catch{setError("Unable to request a reset right now. Please try again later.");}
  finally{setBusy(false);}
 }
 return <section className="mx-auto max-w-md rounded-3xl border bg-white p-8 my-10 space-y-5"><h1 className="text-2xl font-bold">Forgot password?</h1><p className="text-sm text-slate-600">Enter your registered email address.</p>{sent?<p role="status">If your account is eligible, a password reset link will arrive in your email.</p>:<form onSubmit={submit} className="space-y-4"><label className="block">Email<input type="email" required autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} className="block w-full border rounded-xl p-3"/></label><button disabled={busy} className="w-full bg-brand-700 text-white rounded-xl p-3">{busy?"Sending…":"Send reset link"}</button></form>}{error&&<p role="alert" className="text-red-700">{error}</p>}<Link href="/login" className="text-brand-700 underline">Back to login</Link></section>;
}
