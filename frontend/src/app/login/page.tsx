"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { errorMessage, saveVerification, roleHome } from "@/lib/auth";
import { useAuth } from "@/components/AuthProvider";
import { startGoogleLogin } from "@/lib/google-auth";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function LoginPage() {
  const t = useAuthText(),
    router = useRouter(),
    { user } = useAuth();
  useEffect(() => {
    if (user) router.replace(roleHome(user.role));
  }, [user, router]);
  const [mode, setMode] = useState<"password" | "otp">("password"),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      sessionStorage.removeItem("rr_migration");
      const auth = createClient().auth;
      const address = email.trim().toLowerCase();
      if (mode === "password") {
        const { error } = await auth.signInWithPassword({
          email: address,
          password,
        });
        if (error) throw error;
        router.replace("/auth/callback");
      } else {
        const { error } = await auth.signInWithOtp({
          email: address,
          options: { shouldCreateUser: false },
        });
        if (error) throw error;
        saveVerification(address, "login");
        router.push("/verify-email");
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthShell
      title={t("Welcome back", "మళ్లీ స్వాగతం")}
      subtitle={t(
        "Sign in to your Rayachoti Rentals account.",
        "మీ రాయచోటి రెంటల్స్ ఖాతాలోకి ప్రవేశించండి.",
      )}
    >
      <Action
        secondary
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setError("");
          try {
            sessionStorage.removeItem("rr_migration");
            await startGoogleLogin();
          } catch (e) {
            setError(errorMessage(e));
            setBusy(false);
          }
        }}
      >
        <span className="text-lg font-bold text-blue-600" aria-hidden>
          G
        </span>
        {t("Continue with Google", "Google తో కొనసాగండి")}
      </Action>
      <p className="text-center text-xs text-slate-500">
        {t(
          "Google sign-in is for tenants only.",
          "Google లాగిన్ అద్దెదారులకు మాత్రమే.",
        )}
      </p>
      <div className="flex items-center gap-3 text-xs text-slate-500">
        <span className="h-px flex-1 bg-slate-200" />
        {t("or sign in with email", "లేదా ఇమెయిల్‌తో ప్రవేశించండి")}
        <span className="h-px flex-1 bg-slate-200" />
      </div>
      <div
        className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1"
        role="group"
        aria-label={t("Sign-in method", "లాగిన్ విధానం")}
      >
        {(["password", "otp"] as const).map((m) => (
          <button
            key={m}
            aria-pressed={mode === m}
            disabled={busy}
            onClick={() => {
              setMode(m);
              setPassword("");
              setError("");
            }}
            className={
              "min-h-10 rounded-lg px-2 text-sm font-semibold " +
              (mode === m
                ? "bg-white text-brand-700 shadow-sm"
                : "text-slate-600")
            }
          >
            {m === "password"
              ? t("Password", "పాస్‌వర్డ్")
              : t("Email OTP", "ఇమెయిల్ కోడ్")}
          </button>
        ))}
      </div>
      {error && <Notice error>{error}</Notice>}
      <form onSubmit={submit} className="space-y-4">
        <Field
          label={t("Email address", "ఇమెయిల్ చిరునామా")}
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={busy}
        />
        {mode === "password" && (
          <>
            <Field
              label={t("Password", "పాస్‌వర్డ్")}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={busy}
            />
            <p className="text-right text-sm">
              <AuthLink href="/forgot-password">
                {t("Forgot password?", "పాస్‌వర్డ్ మర్చిపోయారా?")}
              </AuthLink>
            </p>
          </>
        )}
        {mode === "otp" && (
          <p className="text-xs text-slate-600">
            {t(
              "Email codes are for tenants and landlords only. Staff must use a password.",
              "ఇమెయిల్ కోడ్ అద్దెదారులు మరియు యజమానులకు మాత్రమే.",
            )}
          </p>
        )}
        <Action busy={busy} type="submit">
          {mode === "password"
            ? t("Sign in", "లాగిన్")
            : t("Send email code", "ఇమెయిల్ కోడ్ పంపండి")}
        </Action>
      </form>
      <p className="text-center text-sm">
        <AuthLink href="/migrate-account">
          {t(
            "Link an existing mobile account",
            "పాత మొబైల్ ఖాతాను లింక్ చేయండి",
          )}
        </AuthLink>
      </p>
      <p className="border-t pt-4 text-center text-sm text-slate-600">
        {t("New here?", "కొత్త వినియోగదారా?")}{" "}
        <AuthLink href="/signup">
          {t("Create account", "ఖాతా సృష్టించండి")}
        </AuthLink>
      </p>
    </AuthShell>
  );
}
