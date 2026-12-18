"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { errorMessage, PASSWORD_MIN, saveVerification } from "@/lib/auth";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function MigrateAccount() {
  const t = useAuthText(),
    router = useRouter(),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [mode, setMode] = useState<"create" | "signin">("create"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [verified, setVerified] = useState(false);
  useEffect(() => {
    if (new URLSearchParams(location.search).get("verified") === "1") {
      setMode("signin");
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
    try {
      sessionStorage.setItem("rr_migration", "1");
      const address = email.trim().toLowerCase();
      const auth = createClient().auth;
      const { data, error } =
        mode === "create"
          ? await auth.signUp({
              email: address,
              password,
              options: { emailRedirectTo: location.origin + "/auth/callback" },
            })
          : await auth.signInWithPassword({ email: address, password });
      if (error) {
        if (error.code === "email_not_confirmed" && mode === "signin") {
          const sent = await auth.resend({ type: "signup", email: address });
          if (sent.error) throw sent.error;
          saveVerification(address, "migration");
          router.push("/verify-email");
          return;
        }
        throw error;
      }
      if (data.session) router.replace("/auth/callback");
      else {
        saveVerification(address, "migration");
        router.push("/verify-email");
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
      setPassword("");
    }
  }
  return (
    <AuthShell
      title={t("Link your existing account", "మీ పాత ఖాతాను లింక్ చేయండి")}
      subtitle={t(
        "Keep your existing listings, role and history. Verify your email first, then prove ownership of your old mobile account.",
        "మీ పాత ఖాతా సమాచారం అలాగే ఉంటుంది. ముందుగా ఇమెయిల్ ధృవీకరించండి.",
      )}
    >
      <Notice>
        {t(
          "Staff must use the email registered by an administrator. Never share your previous password or verification code.",
          "సిబ్బంది నమోదు చేసిన ఇమెయిల్ ఉపయోగించాలి.",
        )}
      </Notice>
      {verified && <Notice>{t("Email verified. Sign in with your password to link your old account.", "ఇమెయిల్ ధృవీకరించబడింది. పాత ఖాతాను లింక్ చేయడానికి లాగిన్ చేయండి.")}</Notice>}
      {error && <Notice error>{error}</Notice>}
      <form onSubmit={submit} className="space-y-4">
        <Field
          label={t("Registered email", "నమోదు చేసిన ఇమెయిల్")}
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={busy}
        />
        <Field
          label={
            mode === "create"
              ? t("New email password", "కొత్త ఇమెయిల్ పాస్‌వర్డ్")
              : t("Email password", "ఇమెయిల్ పాస్‌వర్డ్")
          }
          type="password"
          autoComplete={mode === "create" ? "new-password" : "current-password"}
          required
          minLength={mode === "create" ? PASSWORD_MIN : 1}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={busy}
        />
        <Action busy={busy} type="submit">
          {mode === "create"
            ? t("Verify email and continue", "ఇమెయిల్ ధృవీకరించి కొనసాగండి")
            : t("Sign in and link", "లాగిన్ చేసి లింక్ చేయండి")}
        </Action>
      </form>
      <Action
        secondary
        type="button"
        disabled={busy}
        onClick={() => {
          setMode(mode === "create" ? "signin" : "create");
          setPassword("");
          setError("");
        }}
      >
        {mode === "create"
          ? t(
              "Already have an email account? Sign in",
              "ఇమెయిల్ ఖాతా ఉందా? లాగిన్ చేయండి",
            )
          : t("Create email credentials", "ఇమెయిల్ ఖాతా సృష్టించండి")}
      </Action>
      <p className="text-center text-sm">
        <AuthLink href="/forgot-password">
          {t("Forgot email password?", "ఇమెయిల్ పాస్‌వర్డ్ మర్చిపోయారా?")}
        </AuthLink>
      </p>
      <p className="text-center text-sm">
        <AuthLink href="/login">
          {t("Back to sign in", "లాగిన్‌కు తిరిగి వెళ్లండి")}
        </AuthLink>
      </p>
    </AuthShell>
  );
}
