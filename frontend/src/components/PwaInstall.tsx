"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Download, X } from "lucide-react";
import { useAppContext } from "./LanguageProvider";

type InstallEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};
type InstallContextValue = { visible: boolean; busy: boolean; install: () => Promise<void> };
const InstallContext = createContext<InstallContextValue | null>(null);

export function PwaInstallProvider({ children }: { children: ReactNode }) {
  const { lang } = useAppContext();
  const t = (en: string, te: string) => lang === "te" ? te : en;
  const deferred = useRef<InstallEvent | null>(null);
  const prompting = useRef(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const [canPrompt, setCanPrompt] = useState(false);
  const [appleMobile, setAppleMobile] = useState(false);
  const [installed, setInstalled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [manualApple, setManualApple] = useState(false);

  useEffect(() => {
    // Preserve the existing FCM worker and scope.
    if (window.isSecureContext && "serviceWorker" in navigator && process.env.NODE_ENV === "production") {
      void navigator.serviceWorker.getRegistration("/").then(reg => {
        if (!reg) return navigator.serviceWorker.register("/firebase-messaging-sw.js", { scope: "/" });
        return reg;
      }).catch(() => {});
    }
    const media = window.matchMedia("(display-mode: standalone)");
    const standalone = navigator as Navigator & { standalone?: boolean };
    const checkInstalled = () => setInstalled(media.matches || standalone.standalone === true);
    setAppleMobile(/iPad|iPhone|iPod/i.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1));
    checkInstalled();
    const capture = (event: Event) => {
      event.preventDefault();
      deferred.current = event as InstallEvent;
      setCanPrompt(true);
    };
    const done = () => {
      deferred.current = null;
      setCanPrompt(false);
      setInstalled(true);
      if (dialog.current?.open) dialog.current.close();
    };
    media.addEventListener("change", checkInstalled);
    window.addEventListener("beforeinstallprompt", capture);
    window.addEventListener("appinstalled", done);
    return () => {
      media.removeEventListener("change", checkInstalled);
      window.removeEventListener("beforeinstallprompt", capture);
      window.removeEventListener("appinstalled", done);
    };
  }, []);

  async function install() {
    if (installed || prompting.current) return;
    const event = deferred.current;
    if (!event) {
      if (appleMobile) {
        setManualApple(true);
        if (!dialog.current?.open) dialog.current?.showModal();
      }
      return;
    }
    prompting.current = true;
    setBusy(true);
    deferred.current = null;
    try {
      // Call directly from the user's click; never show a prompt automatically.
      await event.prompt();
      if ((await event.userChoice).outcome === "accepted") setInstalled(true);
    } catch {
      setManualApple(appleMobile);
      if (!dialog.current?.open) dialog.current?.showModal();
    } finally {
      setCanPrompt(deferred.current !== null);
      prompting.current = false;
      setBusy(false);
    }
  }

  return (
    <InstallContext.Provider value={{ visible: !installed && (canPrompt || appleMobile || busy), busy, install }}>
      {children}
      <dialog ref={dialog} aria-labelledby="rr-install-title" className="fixed inset-0 m-auto w-[calc(100%-2rem)] max-w-sm rounded-2xl border border-slate-200 bg-white p-5 text-slate-900 shadow-xl backdrop:bg-slate-900/50">
        <div className="flex items-start justify-between gap-3">
          <h2 id="rr-install-title" className="text-lg font-bold text-brand-900">{t("Install Rayachoti Rentals", "రాయచోటి రెంటల్స్ ఇన్‌స్టాల్ చేయండి")}</h2>
          <button type="button" autoFocus aria-label={t("Close", "మూసివేయండి")} onClick={() => dialog.current?.close()} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-slate-200"><X size={20} aria-hidden="true" /></button>
        </div>
        {manualApple ? (
          <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed">
            <li>{t("Open this website in Safari.", "ఈ వెబ్‌సైట్‌ను సఫారీలో తెరవండి.")}</li>
            <li>{t("Tap Share, then Add to Home Screen.", "షేర్ నొక్కి, హోమ్ స్క్రీన్‌కు జోడించండి ఎంచుకోండి.")}</li>
            <li>{t("Tap Add to finish.", "పూర్తి చేయడానికి జోడించండి నొక్కండి.")}</li>
          </ol>
        ) : (
          <p className="mt-3 text-sm leading-relaxed">{t("The installation prompt is unavailable. Look for Install app or Add to Home screen in your browser menu.", "ఇన్‌స్టాల్ ఎంపిక అందుబాటులో లేదు. బ్రౌజర్ మెనూలో ఇన్‌స్టాల్ యాప్ లేదా హోమ్ స్క్రీన్‌కు జోడించండి ఎంపికను చూడండి.")}</p>
        )}
      </dialog>
    </InstallContext.Provider>
  );
}

export function PwaInstall({ variant = "footer" }: { variant?: "footer" | "nav" }) {
  const context = useContext(InstallContext);
  const { lang } = useAppContext();
  if (!context?.visible) return null;
  const label = lang === "te" ? "యాప్ ఇన్‌స్టాల్" : "Install app";
  const footer = variant === "footer";
  return (
    <button type="button" disabled={context.busy} aria-busy={context.busy} onClick={() => void context.install()} className={footer
      ? "mt-3 inline-flex min-h-11 items-center gap-2 rounded-xl border border-white/50 px-3 text-sm font-semibold text-white disabled:opacity-60"
      : "inline-flex min-h-11 items-center gap-2 rounded-lg border border-brand-200 bg-brand-50 px-3 text-sm font-semibold text-brand-900 hover:bg-brand-100 disabled:opacity-60"}>
      <Download size={17} className="shrink-0" aria-hidden="true" />
      <span>{footer ? (lang === "te" ? "రాయచోటి రెంటల్స్ ఇన్‌స్టాల్ చేయండి" : "Install Rayachoti Rentals") : label}</span>
    </button>
  );
}
