"use client";
import { useAppContext } from "./LanguageProvider";
export function LocalText({en,te}:{en:string;te:string}) {
  const {lang}=useAppContext();
  return <>{lang==="te"?te:en}</>;
}
