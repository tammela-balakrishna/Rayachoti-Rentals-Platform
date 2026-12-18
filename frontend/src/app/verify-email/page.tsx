"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import {
  readVerification,
  saveVerification,
  errorMessage,
  type Verification,
} from "@/lib/auth";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
// Match the hosted project; override for a six-digit email OTP deployment.
const OTP_LENGTH = process.env.NEXT_PUBLIC_EMAIL_OTP_LENGTH === "6" ? 6 : 8;

export default function VerifyEmail() {
  const t = useAuthText(),
    router = useRouter(),
    [request, setRequest] = useState<Verification | null>(null),
    [ready, setReady] = useState(false),
    [code, setCode] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [now, setNow] = useState(Date.now());
  useEffect(() => {
    setRequest(readVerification());
    setReady(true);
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const wait = request
    ? Math.max(0, Math.ceil((request.sentAt + 60000 - now) / 1000))
    : 0;
  async function verify(e: FormEvent) {
    e.preventDefault();
    if (!request || code.length !== OTP_LENGTH || busy) return;
    setBusy(true);
    setError("");
    try {
      const auth = createClient().auth;
      const { data, error } = await auth.verifyOtp({
        email: request.email,
        token: code.trim(),
        type: "email",
      });
      if (error || !data.session)
        throw error ?? new Error("Verification did not establish a session.");
      // Confirmation proves email ownership, not an application login.
      const signedOut = await auth.signOut({ scope: "local" });
      if (signedOut.error) throw signedOut.error;
      sessionStorage.removeItem("rr_email_verification");
      sessionStorage.setItem("rr_verified_email", request.email);
      router.replace(request.kind === "migration" ? "/migrate-account?verified=1" : "/login?verified=1");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function resend() {
    if (!request || wait) return;
    setBusy(true);
    setError("");
    try {
      const auth = createClient().auth;
      const result = await auth.resend({ type: "signup", email: request.email });
      if (result.error) throw result.error;
      saveVerification(request.email, request.kind);
      setRequest(readVerification());
      setNow(Date.now());
      setCode("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthShell
      title={t("Verify your email", "మీ ఇమెయిల్‌ను ధృవీకరించండి")}
      subtitle={t(
        `Enter the ${OTP_LENGTH}-digit verification code sent to your inbox.`,
        `మీ ఇమెయిల్‌కు పంపిన ${OTP_LENGTH} అంకెల కోడ్ నమోదు చేయండి.`,
      )}
    >
      {!ready ? (
        <p role="status">{t("Loading…", "లోడ్ అవుతోంది…")}</p>
      ) : !request ? (
        <Notice error>
          {t(
            "No pending verification. Start again from sign in.",
            "ధృవీకరణ అభ్యర్థన లేదు. మళ్లీ లాగిన్ చేయండి.",
          )}
        </Notice>
      ) : (
        <>
          <Notice>
            <span className="break-all">{request.email}</span>
            <br />
            {t(
              "Use the latest code before it expires.",
              "గడువు ముగిసే ముందు తాజా కోడ్ ఉపయోగించండి.",
            )}
          </Notice>
          {error && <Notice error>{error}</Notice>}
          <form onSubmit={verify} className="space-y-4">
            <Field
              label={t("Verification code", "ధృవీకరణ కోడ్")}
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern={`[0-9]{${OTP_LENGTH}}`}
              maxLength={OTP_LENGTH}
              required
              value={code}
              onChange={(e) =>
                setCode(e.target.value.replace(/\D/g, "").slice(0, OTP_LENGTH))
              }
              disabled={busy}
            />
            <Action type="submit" busy={busy} disabled={code.length !== OTP_LENGTH}>
              {t("Verify email", "ఇమెయిల్ ధృవీకరించండి")}
            </Action>
          </form>
          <Action
            type="button"
            secondary
            disabled={busy || wait > 0}
            onClick={resend}
          >
            {wait
              ? t("Resend in", "మళ్లీ పంపే సమయం") + " " + wait + "s"
              : t("Resend code", "మళ్లీ కోడ్ పంపండి")}
          </Action>
          <p className="text-center text-sm">
            <AuthLink
              href={
                request.kind === "migration" ? "/migrate-account" : "/signup"
              }
            >
              {t(
                "Change email / start again",
                "ఇమెయిల్ మార్చండి / మళ్లీ ప్రారంభించండి",
              )}
            </AuthLink>
          </p>
        </>
      )}
      <p className="text-center text-sm">
        <AuthLink href="/login">
          {t("Back to sign in", "లాగిన్‌కు తిరిగి వెళ్లండి")}
        </AuthLink>
      </p>
    </AuthShell>
  );
}
