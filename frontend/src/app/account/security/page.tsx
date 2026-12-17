"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/AuthProvider";
import { errorMessage } from "@/lib/auth";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function SecurityPage() {
  const router = useRouter(),
    t = useAuthText(),
    { logout } = useAuth(),
    [factor, setFactor] = useState(""),
    [qr, setQr] = useState(""),
    [secret, setSecret] = useState(""),
    [code, setCode] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function prepare() {
    setBusy(true);
    setError("");
    try {
      const auth = createClient().auth;
      const { data, error } = await auth.mfa.listFactors();
      if (error) throw error;
      const existing = data.totp.find((f) => f.status === "verified");
      if (existing) {
        setFactor(existing.id);
        return;
      }
      const result = await auth.mfa.enroll({
        factorType: "totp",
        friendlyName: "Rayachoti Rentals",
      });
      if (result.error) throw result.error;
      setFactor(result.data.id);
      setQr(result.data.totp.qr_code);
      setSecret(result.data.totp.secret);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function verify(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { error } = await createClient().auth.mfa.challengeAndVerify({
        factorId: factor,
        code,
      });
      if (error) throw error;
      setSecret("");
      setQr("");
      router.replace("/auth/callback");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function cancel() {
    setBusy(true);
    try {
      if (qr && factor) {
        const { error } = await createClient().auth.mfa.unenroll({
          factorId: factor,
        });
        if (error) throw error;
      }
      await logout();
      router.replace("/login");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthShell
      title={t("Account security", "ఖాతా భద్రత")}
      subtitle={t(
        "Use an authenticator app to verify your identity. Administrators must complete this step.",
        "మీ గుర్తింపును ధృవీకరించడానికి ఆథెంటికేటర్ యాప్ ఉపయోగించండి.",
      )}
    >
      {error && <Notice error>{error}</Notice>}
      {!factor && (
        <Action type="button" busy={busy} onClick={prepare}>
          {t(
            "Set up or verify authenticator",
            "ఆథెంటికేటర్ సెటప్ లేదా ధృవీకరణ",
          )}
        </Action>
      )}
      {qr && (
        <>
          <img
            src={qr}
            alt="Authenticator enrollment QR code"
            className="mx-auto h-44 w-44"
          />
          <p className="break-all text-sm">
            {t("Manual setup key:", "మాన్యువల్ సెటప్ కీ:")} {secret}
          </p>
          <Notice>
            {t("Keep this setup key private.", "సెటప్ కీని గోప్యంగా ఉంచండి.")}
          </Notice>
        </>
      )}
      {factor && (
        <form className="space-y-4" onSubmit={verify}>
          <Field
            label={t("Authenticator code", "ఆథెంటికేటర్ కోడ్")}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            pattern="[0-9]{6}"
            value={code}
            onChange={(e) =>
              setCode(e.target.value.replace(/\D/g, "").slice(0, 6))
            }
            required
          />
          <Action type="submit" busy={busy} disabled={code.length !== 6}>
            {t("Verify code", "కోడ్ ధృవీకరించండి")}
          </Action>
        </form>
      )}
      <Action secondary type="button" disabled={busy} onClick={cancel}>
        {t("Cancel and sign out", "రద్దు చేసి లాగౌట్ చేయండి")}
      </Action>
      <p className="text-xs text-slate-600">
        {t(
          "Lost your authenticator? Contact the account administrator for identity-verified recovery. Password reset does not bypass MFA.",
          "ఆథెంటికేటర్ పోయిందా? సహాయం కోసం నిర్వాహకుడిని సంప్రదించండి.",
        )}
      </p>
    </AuthShell>
  );
}
