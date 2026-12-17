"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAppContext } from "@/components/LanguageProvider";
import { createClient } from "@/lib/supabase/client";
import { exchangeGoogleCode } from "@/lib/google-auth";
import { getApiBaseUrl } from "@/lib/api";
import type { UserPublic } from "@/lib/types";

export default function CallbackPage() {
  const started = useRef(false);
  const router = useRouter();
  const {setAuthSession, lang} = useAppContext();
  const [session,setSession] = useState<{access_token:string;refresh_token:string}|null>(null);
  const [error,setError] = useState("");
  const [link,setLink] = useState(false);
  const [busy,setBusy] = useState(true);
  const [name,setName] = useState("");
  const [phone,setPhone] = useState("");
  const [password,setPassword] = useState("");
  const [accepted,setAccepted] = useState(false);
  const [legalVersion,setLegalVersion] = useState("");
  const [email,setEmail] = useState("");
  const [role,setRole] = useState<"tenant"|"landlord">("tenant");
  useEffect(() => {
    if(started.current) return;
    started.current=true;
    const code = new URLSearchParams(location.search).get("code");
    history.replaceState(null,"",location.pathname);

    void (async()=>{
      try {
        const s=code ? await exchangeGoogleCode(code) : (await createClient().auth.getSession()).data.session;
        if(!s) throw new Error("Sign-in session not found. Please log in again.");
        const res=await fetch(getApiBaseUrl()+"/api/v1/auth/me",{headers:{Authorization:"Bearer "+s.access_token}});
        if(res.ok){const user:UserPublic=await res.json();setAuthSession(s.access_token,s.refresh_token,user);router.replace(user.role==="admin"?"/admin":user.role==="field_agent"?"/admin/verifications":user.role==="landlord"?"/dashboard":"/");return;}
        const body=await res.json();
        if(res.status===403 && body.detail==="Application account linking required.") {
          const {data,error}=await createClient().auth.getUser();
          if(error||!data.user)throw new Error("Unable to verify account.");
          setEmail(data.user.email??"");
          setRole(data.user.user_metadata.requested_role==="landlord"?"landlord":"tenant");
          const metadata=data.user.user_metadata;
          setName(typeof metadata.name==="string"?metadata.name:typeof metadata.full_name==="string"?metadata.full_name:"");
          setPhone(typeof metadata.phone==="string"?metadata.phone:"");
          const legal=await fetch(getApiBaseUrl()+"/api/v1/legal/version",{cache:"no-store"});
          if(!legal.ok)throw new Error("Unable to load current legal policies.");
          setLegalVersion((await legal.json()).version);
          setSession(s);
        }
        else if(res.status===403 && body.detail==="Administrator MFA required.") router.replace("/account/security");
        else throw new Error("Unable to sign in with this account.");
      } catch(e){setError(e instanceof Error?e.message:"Sign-in failed.");}
      finally{setBusy(false);}
    })();
  },[router,setAuthSession]);
  async function submit(e:FormEvent){
    e.preventDefault();if(!session)return;
    setBusy(true);setError("");
    try{
      const {data}=await createClient().auth.getSession();
      if(!data.session || data.session.user.email!==email)throw new Error("Session changed. Sign in again.");
      const res=await fetch(getApiBaseUrl()+"/api/v1/auth/supabase/"+(link?"link":"onboard"),{method:"POST",headers:{Authorization:"Bearer "+data.session.access_token,"Content-Type":"application/json"},body:JSON.stringify(link?{phone,password}:{name,phone,role,preferred_lang:lang,legal_version:legalVersion,legal_accepted:accepted})});
      if(res.status===403){const body=await res.json();if(body.detail==="Administrator MFA required."){router.replace("/account/security");return;}throw new Error(body.detail||"Access denied.");}
      if(!res.ok)throw new Error(res.status===409?"Account conflict. Try linking your existing account.":"Unable to complete account. Check your details.");
      const user:UserPublic=await res.json();
      setAuthSession(data.session.access_token,data.session.refresh_token,user);router.replace("/");
    }catch(e){setError(e instanceof Error?e.message:"Request failed.");}finally{setBusy(false);setPassword("");}
  }
  return <main className="mx-auto max-w-lg py-10"><div className="rounded-3xl border bg-white p-6 space-y-4">
    <h1 className="text-xl font-bold">Complete your account</h1>
    {error&&<p role="alert" className="text-red-700">{error}</p>}
    {busy&&<p>Processing your request…</p>}
    {session&&<form onSubmit={submit} className="space-y-4">
      <label className="block">Verified email<input readOnly value={email} className="block w-full border rounded-lg p-2 bg-slate-50"/></label>
      <button type="button" className="text-brand-700 underline" onClick={()=>{setLink(!link);setError("");}}>{link?"Create a new profile":"Link an existing account"}</button>
      {!link&&<label className="block">Account type<select value={role} onChange={e=>setRole(e.target.value==="landlord"?"landlord":"tenant")} className="block w-full border rounded-lg p-2"><option value="tenant">Looking to rent</option><option value="landlord">Property owner</option></select></label>}
      {!link&&<label className="block">Full name<input required minLength={2} maxLength={120} className="block w-full border rounded-lg p-2" value={name} onChange={e=>setName(e.target.value)}/></label>}
      <label className="block">Mobile number<input required type="tel" className="block w-full border rounded-lg p-2" value={phone} onChange={e=>setPhone(e.target.value)}/></label>
      {link?<label className="block">Existing password<input required type="password" autoComplete="current-password" className="block w-full border rounded-lg p-2" value={password} onChange={e=>setPassword(e.target.value)}/></label>:<label className="block"><input type="checkbox" required checked={accepted} onChange={e=>setAccepted(e.target.checked)}/> I accept the <a href="/terms-and-conditions" target="_blank" rel="noreferrer" className="underline">terms</a> and <a href="/privacy-policy" target="_blank" rel="noreferrer" className="underline">privacy policy</a>.</label>}
      <button disabled={busy||(!link&&!legalVersion)} className="w-full rounded-xl bg-brand-700 text-white p-3">{link?"Link account":"Complete profile"}</button>
    </form>}
    <a href="/login" className="block text-brand-700 underline">Return to login</a>
  </div></main>;
}
