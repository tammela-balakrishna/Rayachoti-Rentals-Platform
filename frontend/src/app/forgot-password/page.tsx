"use client";
import { useState, type FormEvent } from "react";
import { createClient } from "@/lib/supabase/client";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function ForgotPassword() {
  const t = useAuthText(),
    [email, setEmail] = useState(""),
    [busy, setBusy] = useState(false),
    [sent, setSent] = useState(false),
    [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { error } = await createClient().auth.resetPasswordForEmail(
        email.trim().toLowerCase(),
        { redirectTo: location.origin + "/reset-password" },
      );
      if (error) throw error;
      setSent(true);
    } catch {
      setError(
        t(
          "Unable to request a reset. Please try again later.",
          "పాస్‌వర్డ్ రీసెట్ చేయలేకపోయాము. మళ్లీ ప్రయత్నించండి.",
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthShell
      title={t("Forgot password?", "పాస్‌వర్డ్ మర్చిపోయారా?")}
      subtitle={t(
        "Enter the email associated with your account.",
        "మీ ఖాతాకు సంబంధించిన ఇమెయిల్ నమోదు చేయండి.",
      )}
    >
      {error && <Notice error>{error}</Notice>}
      {sent ? (
        <Notice>
          {t(
            "If your account is eligible, a password reset link will arrive in your email.",
            "మీ ఖాతా అర్హత ఉంటే రీసెట్ లింక్ ఇమెయిల్‌కు వస్తుంది.",
          )}
        </Notice>
      ) : (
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
          <Action type="submit" busy={busy}>
            {t("Send reset link", "రీసెట్ లింక్ పంపండి")}
          </Action>
        </form>
      )}
      <p className="text-sm">
        <AuthLink href="/migrate-account">
          {t(
            "Still using a mobile account? Link it first.",
            "పాత మొబైల్ ఖాతా వాడుతున్నారా? ముందుగా లింక్ చేయండి.",
          )}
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
