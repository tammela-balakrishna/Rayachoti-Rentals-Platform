"use client";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAppContext } from "@/components/LanguageProvider";
import { createClient } from "@/lib/supabase/client";
import {
  errorMessage,
  PASSWORD_MIN,
  saveVerification,
  validPhone,
} from "@/lib/auth";
import { getApiBaseUrl } from "@/lib/api";
import {
  Action,
  AuthShell,
  Field,
  Notice,
  AuthLink,
  useAuthText,
} from "@/components/auth/AuthUI";
export default function SignupPage() {
  const t = useAuthText(),
    { lang } = useAppContext(),
    router = useRouter();
  const [role, setRole] = useState<"tenant" | "landlord">("tenant"),
    [name, setName] = useState(""),
    [phone, setPhone] = useState(""),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [accepted, setAccepted] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (!validPhone(phone)) {
      setError(
        t(
          "Enter a valid Indian mobile number.",
          "సరైన భారతీయ మొబైల్ నంబర్ నమోదు చేయండి.",
        ),
      );
      return;
    }
    setBusy(true);
    try {
      sessionStorage.removeItem("rr_migration");
      const address = email.trim().toLowerCase();
      const legal = await fetch(getApiBaseUrl() + "/api/v1/legal/version", {
        cache: "no-store",
      });
      if (!legal.ok) throw new Error("Unable to load current policies.");
      const { version } = await legal.json();
      const { data, error } = await createClient().auth.signUp({
        email: address,
        password,
        options: {
          data: {
            name: name.trim(),
            phone,
            requested_role: role,
            preferred_lang: lang,
            legal_version: version,
            legal_accepted: accepted,
          },
          emailRedirectTo: location.origin + "/auth/callback",
        },
      });
      if (error) throw error;
      if (data.session) router.replace("/auth/callback");
      else {
        saveVerification(address, "signup");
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
      title={t("Create your account", "మీ ఖాతాను సృష్టించండి")}
      subtitle={t(
        "Find a home or list your rental property.",
        "ఇల్లు కనుగొనండి లేదా మీ ఆస్తిని నమోదు చేయండి.",
      )}
    >
      {error && <Notice error>{error}</Notice>}
      <form onSubmit={submit} className="space-y-4">
        <fieldset disabled={busy}>
          <legend className="mb-2 text-sm font-semibold">
            {t("I am a", "నేను")}
          </legend>
          <div className="grid grid-cols-2 gap-2">
            {(["tenant", "landlord"] as const).map((r) => (
              <button
                key={r}
                type="button"
                aria-pressed={role === r}
                onClick={() => setRole(r)}
                className={
                  "min-h-11 rounded-xl border px-2 text-sm font-semibold " +
                  (role === r
                    ? "border-brand-600 bg-brand-50 text-brand-700"
                    : "border-slate-300 text-slate-600")
                }
              >
                {r === "tenant"
                  ? t("Tenant", "అద్దెదారు")
                  : t("Property owner", "ఆస్తి యజమాని")}
              </button>
            ))}
          </div>
        </fieldset>
        <Field
          label={t("Full name", "పూర్తి పేరు")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoComplete="name"
          required
          minLength={2}
          maxLength={120}
          disabled={busy}
        />
        <Field
          label={t("Mobile number", "మొబైల్ నంబర్")}
          type="tel"
          autoComplete="tel"
          required
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          disabled={busy}
        />
        <Field
          label={t("Email address", "ఇమెయిల్ చిరునామా")}
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={busy}
        />
        <Field
          label={t(
            "Password (at least 8 characters)",
            "పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)",
          )}
          type="password"
          autoComplete="new-password"
          required
          minLength={PASSWORD_MIN}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={busy}
        />
        <label className="flex items-start gap-3 text-sm leading-relaxed text-slate-600">
          <input
            required
            type="checkbox"
            checked={accepted}
            onChange={(e) => setAccepted(e.target.checked)}
            className="mt-1 h-5 w-5 shrink-0"
            disabled={busy}
          />
          <span>
            {t(
              "I am at least 18 and accept the",
              "నాకు 18 సంవత్సరాలు నిండాయి మరియు అంగీకరిస్తున్నాను",
            )}{" "}
            <Link
              target="_blank"
              href="/terms-and-conditions"
              className="font-semibold text-brand-700 underline"
            >
              {t("Terms", "నిబంధనలు")}
            </Link>{" "}
            {t("and", "మరియు")}{" "}
            <Link
              target="_blank"
              href="/privacy-policy"
              className="font-semibold text-brand-700 underline"
            >
              {t("Privacy Policy", "గోప్యతా విధానం")}
            </Link>
            .
          </span>
        </label>
        <Action busy={busy} type="submit">
          {t("Create account", "ఖాతా సృష్టించండి")}
        </Action>
      </form>
      <p className="text-center text-sm text-slate-600">
        {t("Already registered?", "ఇప్పటికే ఖాతా ఉందా?")}{" "}
        <AuthLink href="/login">{t("Sign in", "లాగిన్")}</AuthLink>
      </p>
    </AuthShell>
  );
}
