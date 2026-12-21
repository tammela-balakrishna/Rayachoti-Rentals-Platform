"use client";

import { useEffect, useRef, type ReactNode } from "react";

/** Native modal keeps keyboard focus inside and the underlying page inert. */
export function ResponsiveDialog({
  title,
  onClose,
  wide = false,
  sheet = false,
  children,
}: {
  title: string;
  onClose: () => void;
  wide?: boolean;
  sheet?: boolean;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const previousOverflow = document.body.style.overflow;
    const opener = document.activeElement as HTMLElement | null;
    dialog.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      dialog.close();
      document.body.style.overflow = previousOverflow;
      opener?.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      className={`fixed inset-0 m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-1rem)] overflow-y-auto overscroll-contain rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-2xl backdrop:bg-slate-950/60 sm:rounded-2xl ${sheet ? "max-sm:bottom-0 max-sm:top-auto max-sm:mx-0 max-sm:mb-0 max-sm:w-full max-sm:max-w-full max-sm:max-h-[85dvh] max-sm:rounded-b-none max-sm:pb-[env(safe-area-inset-bottom)]" : ""} ${wide ? "max-w-3xl" : "max-w-md"}`}
    >
      {children}
    </dialog>
  );
}
