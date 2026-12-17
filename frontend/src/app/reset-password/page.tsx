"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { createClient, authConfigured } from "@/lib/supabase/client";
import { clearLegacy, errorMessage, PASSWORD_MIN } from "@/lib/auth";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function ResetPassword() {
  const t = useAuthText(),
    router = useRouter(),
    started = useRef(false),
    [ready, setReady] = useState(false),
    [busy, setBusy] = useState(true),
    [password, setPassword] = useState(""),
    [confirm, setConfirm] = useState(""),
    [error, setError] = useState("");
  useEffect(() => {
    if (started.current || !authConfigured) return;
    started.current = true;
    void (async () => {
      try {
        const params = new URLSearchParams(location.search),
          code = params.get("code"),
          hash = params.get("token_hash");
        history.replaceState(null, "", location.pathname);
        const auth = createClient().auth;
        const result =
          hash && params.get("type") === "recovery"
            ? await auth.verifyOtp({ token_hash: hash, type: "recovery" })
            : code
              ? await auth.exchangeCodeForSession(code)
              : null;
        if (!result || result.error || !result.data.session)
          throw new Error("Invalid or expired reset link.");
        // PKCE verifier records the recovery redirect type; a normal OAuth code is not a reset link.
        if (
          !hash &&
          (!("redirectType" in result.data) ||
            result.data.redirectType !== "recovery")
        )
          throw new Error("Invalid recovery session.");
        setReady(true);
      } catch {
        setError("Invalid or expired reset link. Request a new one.");
      } finally {
        setBusy(false);
      }
    })();
  }, []);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!ready) return;
    if (password !== confirm) {
      setError(t("Passwords do not match.", "పాస్‌వర్డ్‌లు సరిపోలడం లేదు."));
      return;
    }
    setBusy(true);
    setError("");
    try {
      const auth = createClient().auth;
      const { error } = await auth.updateUser({ password });
      if (error) throw error;
      setReady(false);
      setPassword("");
      setConfirm("");
      const result = await auth.signOut({ scope: "global" });
      clearLegacy();
      if (result.error) {
        setError(
          "Password updated, but sign-out failed. Sign out before continuing.",
        );
        return;
      }
      router.replace("/login");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthShell
      title={t("Reset password", "పాస్‌వర్డ్ రీసెట్")}
      subtitle={t(
        "Choose a new password with at least 8 characters.",
        "కనీసం 8 అక్షరాల కొత్త పాస్‌వర్డ్ ఎంచుకోండి.",
      )}
    >
      {busy && !ready && (
        <p role="status">
          {t("Verifying reset link…", "రీసెట్ లింక్ ధృవీకరిస్తోంది…")}
        </p>
      )}
      {error && <Notice error>{error}</Notice>}
      {ready && (
        <form onSubmit={submit} className="space-y-4">
          <Field
            type="password"
            label={t("New password", "కొత్త పాస్‌వర్డ్")}
            autoComplete="new-password"
            minLength={PASSWORD_MIN}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            disabled={busy}
          />
          <Field
            type="password"
            label={t("Confirm password", "పాస్‌వర్డ్ నిర్ధారించండి")}
            autoComplete="new-password"
            minLength={PASSWORD_MIN}
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            required
            disabled={busy}
          />
          <Action type="submit" busy={busy}>
            {t("Update password", "పాస్‌వర్డ్ మార్చండి")}
          </Action>
        </form>
      )}
      <p className="text-center text-sm">
        <AuthLink href="/forgot-password">
          {t("Request a new link", "కొత్త లింక్ కోరండి")}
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
