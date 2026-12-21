"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { Bot, Maximize2, Minimize2, Minus, MoveUpLeft } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { useAppContext } from "./LanguageProvider";
import { useAuth } from "./AuthProvider";
import { buttonClass, primary } from "./rental-chat-styles";

const RentalChat = dynamic(() => import("./RentalChat").then(module => module.RentalChat), {
  ssr: false,
  loading: () => <div role="status" className="p-4 text-sm text-emerald-900">Loading assistant…</div>,
});

type Size = { width: number; height: number };
type Viewport = Size & { right: number; bottom: number };
const DEFAULT_VIEWPORT: Viewport = { width: 390, height: 844, right: 0, bottom: 0 };
const controlClass = "inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-white transition hover:bg-white/15 focus-visible:outline-white";
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

function useChatViewport() {
  const [viewport, setViewport] = useState(DEFAULT_VIEWPORT);
  useEffect(() => {
    const visual = window.visualViewport;
    const measure = () => {
      const width = visual?.width ?? window.innerWidth;
      const height = visual?.height ?? window.innerHeight;
      setViewport({
        width, height,
        right: Math.max(0, window.innerWidth - width - (visual?.offsetLeft ?? 0)),
        bottom: Math.max(0, window.innerHeight - height - (visual?.offsetTop ?? 0)),
      });
    };
    measure();
    window.addEventListener("resize", measure);
    visual?.addEventListener("resize", measure);
    visual?.addEventListener("scroll", measure);
    return () => {
      window.removeEventListener("resize", measure);
      visual?.removeEventListener("resize", measure);
      visual?.removeEventListener("scroll", measure);
    };
  }, []);
  return viewport;
}

function ChatWindow({ eligible }: { eligible: boolean }) {
  const { lang } = useAppContext();
  const tr = (en: string, te: string) => lang === "te" ? te : en;
  const viewport = useChatViewport();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [opened, setOpened] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [preferred, setPreferred] = useState<Size | null>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const minimize = useRef<HTMLButtonElement | null>(null);
  const attachMinimize = useCallback((node: HTMLButtonElement | null) => {
    minimize.current = node;
    if (node && open) node.focus({ preventScroll: true });
  }, [open]);
  const drag = useRef<{ pointer: number; x: number; y: number; size: Size } | null>(null);
  const gap = viewport.width < 640 ? 12 : 24;
  const maxWidth = Math.max(1, Math.min(viewport.width - gap * 2, 1000));
  const dockSpace=viewport.bottom>100||viewport.height<420?0:pathname.startsWith("/properties/")&&viewport.width<1024?82:viewport.width<768?64:0;
  const maxHeight = Math.max(1, viewport.height - gap * 2 - dockSpace);
  const fit = (size: Size): Size => ({
    width: clamp(size.width, Math.min(320, maxWidth), maxWidth),
    height: clamp(size.height, Math.min(320, maxHeight), maxHeight),
  });
  const normalSize = fit(preferred ?? { width: 410, height: Math.min(620, viewport.height * 0.76) });
  const size = expanded ? { width: maxWidth, height: maxHeight } : normalSize;
  const right = `calc(${viewport.right + gap}px + env(safe-area-inset-right, 0px))`;
  const bottom = `calc(${viewport.bottom + gap}px + env(safe-area-inset-bottom, 0px))`;

  useEffect(() => {
    if (open) minimize.current?.focus({ preventScroll: true });
  }, [open]);

  function collapse() {
    setOpen(false);
    requestAnimationFrame(() => launcher.current?.focus({ preventScroll: true }));
  }
  function startResize(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY, size };
    setExpanded(false);
    setPreferred(fit(size));
  }
  function moveResize(event: PointerEvent<HTMLButtonElement>) {
    const start = drag.current;
    if (!start || start.pointer !== event.pointerId) return;
    setPreferred(fit({ width: start.size.width + start.x - event.clientX, height: start.size.height + start.y - event.clientY }));
  }
  function keyboardResize(event: KeyboardEvent<HTMLButtonElement>) {
    const delta = { ArrowLeft: [32, 0], ArrowRight: [-32, 0], ArrowUp: [0, 32], ArrowDown: [0, -32] }[event.key];
    if (!delta) return;
    event.preventDefault();
    setExpanded(false);
    setPreferred(fit({ width: size.width + delta[0], height: size.height + delta[1] }));
  }

  const controls = <>
    <button type="button" className={controlClass} onClick={() => setExpanded(value => !value)}
      aria-label={expanded ? tr("Restore chat size","చాట్ పరిమాణం తిరిగి ఉంచండి") : tr("Expand chat","చాట్ విస్తరించండి")}
      title={expanded ? tr("Restore size","పరిమాణం తిరిగి ఉంచండి") : tr("Expand","విస్తరించండి")}>
      {expanded ? <Minimize2 aria-hidden="true" className="h-4 w-4"/> : <Maximize2 aria-hidden="true" className="h-4 w-4"/>}
    </button>
    <button ref={attachMinimize} type="button" className={controlClass} onClick={collapse} aria-label={tr("Minimize chat","చాట్ చిన్నది చేయండి")} title={tr("Minimize","చిన్నది చేయండి")}><Minus aria-hidden="true" className="h-5 w-5"/></button>
  </>;

  return <>
    <button ref={launcher} type="button" hidden={open} onClick={() => { setOpened(true); setOpen(true); }}
      aria-controls="floating-rental-chat" aria-expanded={open}
      aria-label={tr("Open rental chat","అద్దె చాట్ తెరవండి")}
      className={`fixed z-40 h-11 items-center gap-2 rounded-full border border-emerald-500 bg-emerald-800 px-3 text-sm sm:h-14 sm:px-4 font-bold text-white shadow-lg shadow-emerald-950/20 transition hover:bg-emerald-900 focus-visible:ring-4 focus-visible:ring-emerald-300 ${open?"hidden":"inline-flex"}`}
      style={{ right, bottom: `calc(${bottom} + ${dockSpace}px)` }}>
      <Bot aria-hidden="true" className="h-6 w-6 shrink-0"/>
      <span className="hidden sm:inline">{tr("Ask AI","AI అడగండి")}</span><span className="sm:hidden" aria-hidden="true">AI</span>
    </button>
    <aside id="floating-rental-chat" aria-label={tr("Rayachoti rental chat","రాయచోటి అద్దె చాట్")} hidden={!open}
      onKeyDown={event => { if(event.key === "Escape"){ event.stopPropagation(); collapse(); } }}
      onClick={event => { if((event.target as HTMLElement).closest("a")) setOpen(false); }}
      className={`fixed z-50 min-w-0 rounded-2xl border border-emerald-200 bg-white shadow-2xl shadow-slate-900/25 ${open?"block":"hidden"}`}
      style={{ right, bottom: `calc(${bottom} + ${dockSpace}px)`, width:size.width, height:size.height,
        maxWidth:`calc(${viewport.width-gap*2}px - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px))`,
        maxHeight:`calc(${viewport.height-gap*2-dockSpace}px - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px))` }}>
      <div className="h-full min-h-0 overflow-hidden rounded-[15px]">
        {eligible ? (opened && <RentalChat compact active={open} windowControls={controls} />) :
          <div className="flex h-full min-h-0 flex-col">
            <header className="flex shrink-0 items-center justify-between gap-2 bg-emerald-900 py-2 pl-7 pr-2 text-white">
              <h2 className="flex min-w-0 items-center gap-2 text-sm font-bold"><Bot aria-hidden="true" className="hidden h-6 w-6 shrink-0 text-emerald-200 min-[380px]:block"/>{tr("Rental assistant","అద్దె సహాయకుడు")}</h2>
              <div className="flex shrink-0 gap-0.5">{controls}</div>
            </header>
            <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-5">
              <Bot aria-hidden="true" className="h-10 w-10 shrink-0 text-emerald-700"/>
              <h3 className="text-xl font-bold text-emerald-950">{tr("Find your next rental","మీ తదుపరి అద్దె ఆస్తిని కనుగొనండి")}</h3>
              <p className="text-sm text-slate-600">{tr("Sign in as a tenant or property owner to chat in English or Telugu.","తెలుగు లేదా ఇంగ్లీష్‌లో చాట్ చేయడానికి అద్దెదారు లేదా యజమానిగా లాగిన్ చేయండి.")}</p>
              <Link className={primary} href="/login?next=%2Fassistant">{tr("Sign in","లాగిన్")}</Link>
              <button type="button" className={buttonClass} onClick={collapse}>{tr("Continue browsing","ఆస్తులు చూడండి")}</button>
            </div>
          </div>}
      </div>
      <button type="button"
        aria-label={tr("Resize chat with arrow keys","బాణం కీలతో చాట్ పరిమాణం మార్చండి")}
        title={tr("Drag to resize · Arrow keys to adjust","లాగి పరిమాణం మార్చండి · బాణం కీలు")}
        className="absolute -left-1 -top-1 flex h-11 w-11 touch-none cursor-nwse-resize items-center justify-center rounded-full border border-emerald-200 bg-white text-emerald-800 shadow-sm hover:bg-emerald-50"
        onPointerDown={startResize} onPointerMove={moveResize}
        onPointerUp={()=>{drag.current=null;}} onPointerCancel={()=>{drag.current=null;}}
        onLostPointerCapture={()=>{drag.current=null;}} onKeyDown={keyboardResize}>
        <MoveUpLeft aria-hidden="true" className="h-4 w-4"/>
      </button>
    </aside>
  </>;
}

export function FloatingRentalChat() {
  const { user, loading } = useAuth();
  const pathname = usePathname();
  // Keep chat out of privileged screens and the dedicated full-page assistant.
  if (loading || pathname === "/assistant" || pathname.startsWith("/admin") ||
      (user && !["tenant", "landlord"].includes(user.role))) return null;
  // Key the mounted conversation to the authenticated identity; logout/account switching clears it.
  return <ChatWindow key={user?.id ?? "guest"} eligible={Boolean(user)} />;
}
