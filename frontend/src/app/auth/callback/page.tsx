"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/components/AuthProvider";
import { useAppContext } from "@/components/LanguageProvider";
import { createClient, authConfigured } from "@/lib/supabase/client";
import { getApiBaseUrl } from "@/lib/api";
import { errorMessage, roleHome, validPhone, isEmailCodeSession } from "@/lib/auth";
import type { UserPublic } from "@/lib/types";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
function oauthSession(token: string) {
  try {
    const p = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return (
      JSON.parse(atob(p)).amr?.some(
        (v: { method: string }) => v.method === "oauth",
      ) === true
    );
  } catch {
    return false;
  }
}
export default function CallbackPage() {
  const t = useAuthText(),
    router = useRouter(),
    { acceptProfile, logout } = useAuth(),
    { lang } = useAppContext(),
    started = useRef(false);
  const [busy, setBusy] = useState(true),
    [error, setError] = useState(""),
    [ready, setReady] = useState(false),
    [link, setLink] = useState(false),
    [email, setEmail] = useState(""),
    [name, setName] = useState(""),
    [phone, setPhone] = useState(""),
    [password, setPassword] = useState(""),
    [role, setRole] = useState<"tenant" | "landlord">("tenant"),
    [oauth, setOauth] = useState(false),
    [accepted, setAccepted] = useState(false),
    [legalVersion, setLegalVersion] = useState("");
  function finish(user: UserPublic) {
    sessionStorage.removeItem("rr_migration");
    sessionStorage.removeItem("rr_email_verification");
    acceptProfile(user);
    router.replace(roleHome(user.role));
  }
  async function complete(token: string, payload: object, isLink: boolean) {
    const res = await fetch(
      getApiBaseUrl() +
        "/api/v1/auth/supabase/" +
        (isLink ? "link" : "onboard"),
      {
        method: "POST",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      },
    );
    const body = await res.json();
    if (res.ok) {
      finish(body);
      return true;
    }
    if (res.status === 403 && body.detail === "Administrator MFA required.") {
      router.replace("/account/security");
      return true;
    }
    if (res.status === 409) {
      setLink(true);
      setError(
        "An existing account matches these details. Link it using your previous credentials.",
      );
      return false;
    }
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : "Check the required account information and try again.",
    );
  }
  useEffect(() => {
    if (started.current || !authConfigured) return;
    started.current = true;
    const run = async () => {
      try {
        const auth = createClient().auth,
          params = new URLSearchParams(location.search),
          code = params.get("code");
        history.replaceState(null, "", location.pathname);
        if (params.has("error"))
          throw new Error(
            "Sign-in was cancelled or could not be completed. Please try again.",
          );
        const result = code
          ? await auth.exchangeCodeForSession(code)
          : await auth.getSession();
        if (result.error || !result.data.session)
          throw new Error("Sign-in session not found. Please sign in again.");
        const s = result.data.session;
        if (isEmailCodeSession(s.access_token)) {
          const migration = sessionStorage.getItem("rr_migration") === "1";
          const signedOut = await auth.signOut({ scope: "local" });
          if (signedOut.error) throw signedOut.error;
          if (s.user.email) sessionStorage.setItem("rr_verified_email", s.user.email);
          sessionStorage.removeItem("rr_email_verification");
          router.replace(migration ? "/migrate-account?verified=1" : "/login?verified=1");
          return;
        }
        const res = await fetch(getApiBaseUrl() + "/api/v1/auth/me", {
            headers: { Authorization: "Bearer " + s.access_token },
            cache: "no-store",
          }),
          body = await res.json();
        if (res.ok) {
          finish(body);
          return;
        }
        if (
          res.status === 403 &&
          body.detail === "Administrator MFA required."
        ) {
          router.replace("/account/security");
          return;
        }
        if (
          res.status !== 403 ||
          body.detail !== "Application account linking required."
        )
          throw new Error(
            typeof body.detail === "string"
              ? body.detail
              : "Unable to sign in with this account.",
          );
        const { data, error } = await auth.getUser();
        if (error || !data.user?.email)
          throw new Error("Unable to verify your email.");
        const metadata = data.user.user_metadata;
        const isOAuth =
          oauthSession(s.access_token) ||
          data.user.app_metadata.provider === "google";
        const verifiedRole = isOAuth
          ? "tenant"
          : metadata.requested_role === "landlord"
            ? "landlord"
            : "tenant";
        const fullName =
          typeof metadata.name === "string"
            ? metadata.name
            : typeof metadata.full_name === "string"
              ? metadata.full_name
              : "";
        const mobile = typeof metadata.phone === "string" ? metadata.phone : "";
        setEmail(data.user.email);
        setName(fullName);
        setPhone(mobile);
        setRole(verifiedRole);
        setOauth(isOAuth);
        const response = await fetch(
          getApiBaseUrl() + "/api/v1/legal/version",
          { cache: "no-store" },
        );
        if (!response.ok)
          throw new Error("Unable to load current legal policies.");
        const version = (await response.json()).version;
        setLegalVersion(version);
        const migrating = sessionStorage.getItem("rr_migration") === "1";
        setLink(migrating);
        setReady(true);
        const consent =
          metadata.legal_accepted === true &&
          metadata.legal_version === version;
        setAccepted(consent);
        if (
          !migrating &&
          !isOAuth &&
          consent &&
          fullName.trim().length >= 2 &&
          validPhone(mobile)
        ) {
          await complete(
            s.access_token,
            {
              name: fullName.trim(),
              phone: mobile,
              role: verifiedRole,
              preferred_lang: metadata.preferred_lang === "te" ? "te" : "en",
              legal_version: version,
              legal_accepted: true,
            },
            false,
          );
        }
      } catch (e) {
        setError(errorMessage(e));
      } finally {
        setBusy(false);
      }
    };
    void run();
    // One callback exchange per mount; backend enforces all authorization.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!validPhone(phone)) {
      setError("Enter a valid Indian mobile number.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const { data, error } = await createClient().auth.getSession();
      if (error || !data.session || data.session.user.email !== email)
        throw new Error("Session changed. Please sign in again.");
      await complete(
        data.session.access_token,
        link
          ? { phone, password }
          : {
              name: name.trim(),
              phone,
              role: oauth ? "tenant" : role,
              preferred_lang: lang,
              legal_version: legalVersion,
              legal_accepted: accepted,
            },
        link,
      );
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
      setPassword("");
    }
  }
  return (
    <AuthShell
      title={
        link
          ? t("Link your existing account", "పాత ఖాతాను లింక్ చేయండి")
          : t("Complete your account", "ఖాతాను పూర్తి చేయండి")
      }
      subtitle={
        link
          ? t(
              "Verify ownership of your existing application account.",
              "మీ పాత ఖాతా యాజమాన్యాన్ని ధృవీకరించండి.",
            )
          : t(
              "Only missing information is required.",
              "లేని వివరాలు మాత్రమే నమోదు చేయండి.",
            )
      }
    >
      {error && <Notice error>{error}</Notice>}
      {busy && (
        <p role="status" className="text-sm">
          {t("Processing…", "ప్రాసెస్ అవుతోంది…")}
        </p>
      )}
      {ready && (
        <form className="space-y-4" onSubmit={submit}>
          <Field
            label={t("Verified email", "ధృవీకరించిన ఇమెయిల్")}
            readOnly
            value={email}
          />
          {!link && (
            <>
              <label className="block text-sm font-semibold">
                {t("Account type", "ఖాతా రకం")}
                <select
                  disabled={oauth || busy}
                  value={oauth ? "tenant" : role}
                  onChange={(e) =>
                    setRole(
                      e.target.value === "landlord" ? "landlord" : "tenant",
                    )
                  }
                  className="mt-1 block min-h-11 w-full rounded-xl border border-slate-300 p-2"
                >
                  <option value="tenant">{t("Tenant", "అద్దెదారు")}</option>
                  {!oauth && (
                    <option value="landlord">
                      {t("Property owner", "ఆస్తి యజమాని")}
                    </option>
                  )}
                </select>
              </label>
              <Field
                label={t("Full name", "పూర్తి పేరు")}
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                minLength={2}
                maxLength={120}
                autoComplete="name"
                disabled={busy}
              />
            </>
          )}
          <Field
            label={t("Mobile number", "మొబైల్ నంబర్")}
            type="tel"
            autoComplete="tel"
            required
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            disabled={busy}
          />
          {link ? (
            <Field
              label={t(
                "Previous mobile account password",
                "పాత మొబైల్ ఖాతా పాస్‌వర్డ్",
              )}
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              disabled={busy}
            />
          ) : (
            <label className="flex items-start gap-2 text-sm">
              <input
                required
                type="checkbox"
                checked={accepted}
                onChange={(e) => setAccepted(e.target.checked)}
                disabled={busy}
                className="mt-1 h-5 w-5 shrink-0"
              />
              <span>
                {t(
                  "I am at least 18 and accept the",
                  "నాకు 18 సంవత్సరాలు నిండాయి మరియు అంగీకరిస్తున్నాను",
                )}{" "}
                <Link
                  href="/terms-and-conditions"
                  target="_blank"
                  className="underline"
                >
                  {t("Terms", "నిబంధనలు")}
                </Link>{" "}
                {t("and", "మరియు")}{" "}
                <Link
                  href="/privacy-policy"
                  target="_blank"
                  className="underline"
                >
                  {t("Privacy Policy", "గోప్యతా విధానం")}
                </Link>
                .
              </span>
            </label>
          )}
          <Action type="submit" busy={busy} disabled={!link && !legalVersion}>
            {link
              ? t("Link account", "ఖాతాను లింక్ చేయండి")
              : t("Complete profile", "ప్రొఫైల్ పూర్తి చేయండి")}
          </Action>
          <Action
            type="button"
            secondary
            disabled={busy}
            onClick={() => {
              setLink(!link);
              setError("");
              setPassword("");
            }}
          >
            {link
              ? t("Create a new profile instead", "కొత్త ప్రొఫైల్ సృష్టించండి")
              : t("I already have an account", "నాకు ఇప్పటికే ఖాతా ఉంది")}
          </Action>
        </form>
      )}
      <Action
        type="button"
        secondary
        disabled={busy}
        onClick={async () => {
          try {
            await logout();
            router.replace("/login");
          } catch (e) {
            setError(errorMessage(e));
          }
        }}
      >
        {t("Return to sign in", "లాగిన్‌కు తిరిగి వెళ్లండి")}
      </Action>
      {!ready && !busy && (
        <p className="text-center text-sm">
          <AuthLink href="/migrate-account">
            {t("Existing mobile account?", "పాత మొబైల్ ఖాతా ఉందా?")}
          </AuthLink>
        </p>
      )}
    </AuthShell>
  );
}
