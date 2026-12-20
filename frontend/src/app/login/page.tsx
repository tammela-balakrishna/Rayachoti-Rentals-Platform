"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { errorMessage, saveVerification, postLoginDestination, rememberPropertyReturn } from "@/lib/auth";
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
    rememberPropertyReturn(new URLSearchParams(location.search).get("next"));
    if (user) router.replace(postLoginDestination(user.role));
  }, [user, router]);
  const [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [verified, setVerified] = useState(false),
    [existingAccount, setExistingAccount] = useState(false),
    [needsVerification, setNeedsVerification] = useState(false);
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    setExistingAccount(params.get("account") === "existing");
    if (params.get("verified") === "1") {
      setVerified(true);
      const address = sessionStorage.getItem("rr_verified_email");
      if (address) setEmail(address);
      sessionStorage.removeItem("rr_verified_email");
    }
  }, []);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNeedsVerification(false);
    try {
      sessionStorage.removeItem("rr_migration");
      const auth = createClient().auth;
      const address = email.trim().toLowerCase();
      const { error } = await auth.signInWithPassword({
        email: address,
        password,
      });
      if (error) {
        setNeedsVerification(error.code === "email_not_confirmed");
        throw error;
      }
      router.replace("/auth/callback");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function resendVerification() {
    setBusy(true);
    setError("");
    try {
      const address = email.trim().toLowerCase();
      const { error } = await createClient().auth.resend({ type: "signup", email: address });
      if (error) throw error;
      saveVerification(address, "signup");
      router.push("/verify-email");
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
      {verified && <Notice>{t("Email verified. Sign in with your password.", "ఇమెయిల్ ధృవీకరించబడింది. పాస్‌వర్డ్‌తో లాగిన్ చేయండి.")}</Notice>}
      {existingAccount && <Notice error>{t("An account already exists with these details. Contact support to recover it safely.", "ఈ వివరాలతో ఖాతా ఇప్పటికే ఉంది. సురక్షితంగా తిరిగి పొందడానికి సహాయం సంప్రదించండి.")}{" "}<AuthLink href="/contact">{t("Contact support", "సహాయం")}</AuthLink></Notice>}
      {error && <Notice error>{error}</Notice>}
      <form onSubmit={submit} className="space-y-4">
        <Field
          label={t("Email address", "ఇమెయిల్ చిరునామా")}
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => { setEmail(e.target.value); setNeedsVerification(false); }}
          disabled={busy}
        />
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
        <Action busy={busy} type="submit">
          {t("Sign in", "లాగిన్")}
        </Action>
        {needsVerification && (
          <Action secondary type="button" disabled={busy} onClick={resendVerification}>
            {t("Resend verification code", "ధృవీకరణ కోడ్ మళ్లీ పంపండి")}
          </Action>
        )}
      </form>
      <div className="flex items-center gap-3 text-xs text-slate-500">
        <span className="h-px flex-1 bg-slate-200" />
        {t("or", "లేదా")}
        <span className="h-px flex-1 bg-slate-200" />
      </div>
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
          "Google sign-in is available for tenants and property owners.",
          "Google లాగిన్ అద్దెదారులకు మరియు ఆస్తి యజమానులకు అందుబాటులో ఉంది.",
        )}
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
