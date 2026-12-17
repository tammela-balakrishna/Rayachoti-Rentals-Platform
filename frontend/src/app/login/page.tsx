"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, KeyRound, Smartphone } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import { googleConfigured, startGoogleLogin } from "@/lib/google-auth";
import { createClient } from "@/lib/supabase/client";
import type { TokenResponse } from "@/lib/types";

export default function LoginPage() {
  const router = useRouter();
  const { setAuthSession } = useAppContext();

  const [email,setEmail]=useState("");
  const [emailOtp,setEmailOtp]=useState("");
  const [emailSent,setEmailSent]=useState(false);
  const [mode, setMode] = useState<"password" | "otp">("password");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [devOtpHint, setDevOtpHint] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handlePasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await clientApiFetch<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ phone, password }),
      });
      setAuthSession(data.access_token, data.refresh_token, data.user);
      if (data.user.role === "admin") {
        router.push("/admin");
      } else if (data.user.role === "field_agent") {
        router.push("/admin/verifications");
      } else if (data.user.role === "landlord") {
        router.push("/dashboard");
      } else {
        router.push("/");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleRequestOtp = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await clientApiFetch<{
        message: string;
        dev_otp?: string | null;
      }>("/api/v1/auth/otp/request", {
        method: "POST",
        body: JSON.stringify({ phone }),
      });
      setOtpSent(true);
      setDevOtpHint(res.dev_otp ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await clientApiFetch<TokenResponse>("/api/v1/auth/otp/verify", {
        method: "POST",
        body: JSON.stringify({ phone, otp_code: otpCode }),
      });
      setAuthSession(data.access_token, data.refresh_token, data.user);
      router.push(data.user.role === "landlord" ? "/dashboard" : "/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "OTP verification failed.");
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (demoPhone: string) => {
    setMode("password");
    setPhone(demoPhone);
    setPassword("Demo@1234");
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
              Welcome Back
            </h1>
            <p className="text-xs text-slate-500">
              Sign in with your 10-digit Indian mobile number
            </p>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-1.5 rounded-full bg-stone-100 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => setMode("password")}
            className={`inline-flex items-center justify-center gap-1.5 rounded-full py-2 transition ${
              mode === "password"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600"
            }`}
          >
            <KeyRound className="h-3.5 w-3.5" /> Password
          </button>
          <button
            type="button"
            onClick={() => setMode("otp")}
            className={`inline-flex items-center justify-center gap-1.5 rounded-full py-2 transition ${
              mode === "otp"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600"
            }`}
          >
            <Smartphone className="h-3.5 w-3.5" /> Mobile OTP
          </button>
        </div>

        {googleConfigured && <div className="mt-5 space-y-3 border rounded-xl p-4"><h2 className="font-bold">Sign in with email</h2><input aria-label="Email" type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="Email address" className="w-full border rounded-lg p-2"/><input aria-label="Email password" type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Password" className="w-full border rounded-lg p-2"/><button type="button" disabled={loading||!email||!password} className="w-full bg-brand-700 text-white rounded-lg p-2" onClick={async()=>{setLoading(true);setError(null);try{const {error}=await createClient().auth.signInWithPassword({email,password});if(error)throw error;router.push("/auth/callback");}catch(e){setError(e instanceof Error?e.message:"Sign-in failed.");}finally{setLoading(false);}}}>Sign in with email</button><button type="button" disabled={loading||!email} className="underline text-brand-700" onClick={async()=>{setLoading(true);setError(null);try{const {error}=await createClient().auth.signInWithOtp({email,options:{shouldCreateUser:false}});if(error)throw error;setEmailSent(true);}catch(e){setError(e instanceof Error?e.message:"Unable to send code.");}finally{setLoading(false);}}}>Send email login code</button>{emailSent&&<><input aria-label="Email verification code" value={emailOtp} onChange={e=>setEmailOtp(e.target.value)} autoComplete="one-time-code" className="w-full border rounded-lg p-2"/><button type="button" disabled={loading||!emailOtp} onClick={async()=>{setLoading(true);try{const {error}=await createClient().auth.verifyOtp({email,token:emailOtp,type:"email"});if(error)throw error;router.push("/auth/callback");}catch(e){setError(e instanceof Error?e.message:"Invalid code.");}finally{setLoading(false);}}}>Verify email code</button></>}</div>}
        {googleConfigured && <button type="button" disabled={loading} className="mt-5 w-full rounded-xl border border-slate-300 bg-white py-3 text-sm font-bold" onClick={async () => {setLoading(true);setError(null);try {await startGoogleLogin();} catch {setError("Unable to start Google login.");setLoading(false);}}}>Continue with Google</button>}

        {error && (
          <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
            {error}
          </div>
        )}

        {mode === "password" ? (
          <form onSubmit={handlePasswordLogin} className="mt-5 space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">
                Mobile Number
              </label>
              <input
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="e.g. 9848010001"
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
              />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-700">
                Password
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-brand-700 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
            >
              {loading ? "Signing In..." : "Sign In"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="mt-5 space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">
                Mobile Number
              </label>
              <div className="mt-1.5 flex gap-2">
                <input
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="9848010001"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
                />
                <button
                  type="button"
                  onClick={handleRequestOtp}
                  disabled={loading || !phone}
                  className="shrink-0 rounded-xl border border-brand-600 px-3.5 py-2 text-xs font-bold text-brand-700 hover:bg-brand-50"
                >
                  {otpSent ? "Resend" : "Send OTP"}
                </button>
              </div>
            </div>

            {devOtpHint && (
              <p className="rounded-xl bg-amber-50 p-2.5 text-xs text-amber-800">
                Local Dev OTP: <strong>{devOtpHint}</strong>
              </p>
            )}

            {otpSent && (
              <>
                <div>
                  <label className="text-xs font-bold text-slate-700">
                    Enter 6-Digit OTP
                  </label>
                  <input
                    type="text"
                    required
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    placeholder="123456"
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
                  />
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-xl bg-brand-700 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
                >
                  {loading ? "Verifying..." : "Verify & Login"}
                </button>
              </>
            )}
          </form>
        )}

        {/* Quick Demo Credentials Fill */}
        <div className="mt-6 rounded-2xl border border-dashed border-stone-300 bg-canvas p-3.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Quick Fill Demo Accounts (Password: Demo@1234)
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => fillDemo("9848010001")}
              className="rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-slate-700 shadow-sm ring-1 ring-stone-200 hover:bg-brand-50"
            >
              Demo Landlord
            </button>
            <button
              type="button"
              onClick={() => fillDemo("9848020001")}
              className="rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-slate-700 shadow-sm ring-1 ring-stone-200 hover:bg-brand-50"
            >
              Demo Tenant
            </button>
            <button
              type="button"
              onClick={() => fillDemo("9848099999")}
              className="rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-emerald-700 shadow-sm ring-1 ring-emerald-200 hover:bg-emerald-50"
            >
              Field Agent
            </button>
            <button
              type="button"
              onClick={() => fillDemo("9848000000")}
              className="rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-brand-700 shadow-sm ring-1 ring-brand-200 hover:bg-brand-50"
            >
              Admin
            </button>
          </div>
        </div>

        <Link href="/forgot-password" className="mt-4 block text-center text-sm font-semibold text-brand-700 underline">Forgot password?</Link>
        <p className="mt-5 text-center text-xs text-slate-600">
          New to Rayachoti Rentals?{" "}
          <Link
            href="/signup"
            className="font-bold text-brand-700 hover:underline"
          >
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
