"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/AuthProvider";
import { errorMessage } from "@/lib/auth";
import { getApiBaseUrl } from "@/lib/api";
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
    [error, setError] = useState(""),
    [activation, setActivation] = useState(false),
    [previousPassword, setPreviousPassword] = useState("");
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
      const { data, error } = await createClient().auth.mfa.challengeAndVerify({
        factorId: factor,
        code,
      });
      if (error) throw error;
      setSecret("");
      setQr("");
      setCode("");
      // Only the backend may decide whether an existing admin needs activation.
      const profile = await fetch(getApiBaseUrl() + "/api/v1/auth/me", {
        headers: { Authorization: "Bearer " + data.access_token },
        cache: "no-store",
      });
      const body = await profile.json();
      if (profile.status === 403 && body.detail === "Administrator account activation required.") {
        setActivation(true);
        return;
      }
      router.replace("/auth/callback");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function activate(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data, error } = await createClient().auth.getSession();
      if (error || !data.session) throw new Error("Sign-in session expired. Sign in again.");
      const response = await fetch(getApiBaseUrl() + "/api/v1/auth/supabase/link", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + data.session.access_token,
          "Content-Type": "application/json",
        },
        // The API derives the admin identity from the verified email, not client input.
        body: JSON.stringify({ password: previousPassword }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Unable to activate account.");
      router.replace("/auth/callback");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setPreviousPassword("");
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
      {!factor && !activation && (
        <Action type="button" busy={busy} onClick={prepare}>
          {t(
            "Set up or verify authenticator",
            "ఆథెంటికేటర్ సెటప్ లేదా ధృవీకరణ",
          )}
        </Action>
      )}
      {qr && !activation && (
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
      {factor && !activation && (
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
      {activation && (
        <form className="space-y-4" onSubmit={activate}>
          <Notice>{t(
            "One-time administrator activation. Enter your previous account password to retain your existing access. No mobile number is needed.",
            "నిర్వాహక ఖాతాను ఒకసారి సక్రియం చేయడానికి పాత పాస్‌వర్డ్ నమోదు చేయండి. మొబైల్ నంబర్ అవసరం లేదు.",
          )}</Notice>
          <Field
            label={t("Previous account password", "పాత ఖాతా పాస్‌వర్డ్")}
            type="password"
            autoComplete="current-password"
            value={previousPassword}
            onChange={(e) => setPreviousPassword(e.target.value)}
            required
            disabled={busy}
          />
          <Action type="submit" busy={busy}>{t("Activate account", "ఖాతాను సక్రియం చేయండి")}</Action>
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
