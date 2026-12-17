"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, Home, Search } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";

import { createClient } from "@/lib/supabase/client";

export default function SignupPage() {
  const router = useRouter();
  const { lang } = useAppContext();

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"tenant" | "landlord">("tenant");
  const [sent,setSent]=useState(false);
  const [code,setCode]=useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const supabase=createClient();
      if(sent){
        const {data,error}=await supabase.auth.verifyOtp({email:email.trim(),token:code.trim(),type:"email"});
        if(error||!data.session)throw error??new Error("Verification did not establish a session.");
        router.push("/auth/callback");
      }else{
        const {data,error}=await supabase.auth.signUp({email:email.trim(),password,options:{data:{name,phone,preferred_lang:lang}}});
        if(error)throw error;
        if(data.session)router.push("/auth/callback");
        else setSent(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg py-8 sm:py-14">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-card sm:p-10">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-700 text-white shadow-sm">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
              Create Your Account
            </h1>
            <p className="text-xs text-slate-500">
              Bala Tech IT Solution • Zero-brokerage Rayachoti rentals
            </p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              disabled
              title="Owner registration migration is pending"
              onClick={() => setRole("landlord")}
              className={`flex items-center justify-center gap-1.5 rounded-2xl border px-3 py-3 text-xs font-bold transition ${
                role === "landlord"
                  ? "border-brand-600 bg-brand-50 text-brand-700 shadow-sm"
                  : "border-slate-200 bg-stone-50 text-slate-600"
              }`}
            >
              <Home className="h-3.5 w-3.5" />
              Property Owner
            </button>
            <button
              type="button"
              onClick={() => setRole("tenant")}
              className={`flex items-center justify-center gap-1.5 rounded-2xl border px-3 py-3 text-xs font-bold transition ${
                role === "tenant"
                  ? "border-brand-600 bg-brand-50 text-brand-700 shadow-sm"
                  : "border-slate-200 bg-stone-50 text-slate-600"
              }`}
            >
              <Search className="h-3.5 w-3.5" />
              Looking to Rent
            </button>
          </div>

          <div>
            <label className="text-xs font-bold text-slate-700">Full Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Srinivas Reddy"
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
            />
          </div>

          <div>
            <label className="text-xs font-bold text-slate-700">
              Mobile Number (10 digits)
            </label>
            <input
              type="tel"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="9876543210"
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
            />
          </div>

          <div>
            <label className="text-xs font-bold text-slate-700">
              Email
            </label>
            <input
              type="email"
              required
              disabled={sent}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
            />
          </div>

          <div>
            <label className="text-xs font-bold text-slate-700">
              Password (min 6 characters)
            </label>
            <input
              type="password"
              disabled={sent}
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
            />
          </div>

          <label className="flex items-start gap-3 text-sm leading-relaxed text-slate-600"><input type="checkbox" required className="mt-1 h-4 w-4 shrink-0" /><span>I confirm I am at least 18 and agree to the <Link href="/terms-and-conditions" target="_blank" className="font-semibold text-brand-700 underline">Terms and Conditions</Link>. I have read the <Link href="/privacy-policy" target="_blank" className="font-semibold text-brand-700 underline">Privacy Policy</Link>.</span></label>
          {sent&&<label className="block text-sm">Enter the code sent to your email<input required autoComplete="one-time-code" inputMode="numeric" value={code} onChange={e=>setCode(e.target.value)} className="block w-full border rounded-xl p-3"/></label>}
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-brand-700 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
          >
            {loading ? "Please wait..." : sent ? "Verify email" : "Create Account"}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-slate-600">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-bold text-brand-700 hover:underline"
          >
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
