"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { DICTIONARY, type Language } from "@/lib/i18n";
import { useAuth } from "./AuthProvider";
import type { UserPublic } from "@/lib/types";

interface AppContextValue {
  lang: Language;
  setLang: (lang: Language) => void;
  t: (key: string) => string;
  user: UserPublic | null;
  setAuthSession: (accessToken: string, refreshToken: string, user: UserPublic) => void;
  logout: () => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Language>("en");
  const { user, setAuthSession, logout } = useAuth();

  useEffect(() => {
    const savedLang = localStorage.getItem("rr_lang");
    if (savedLang === "en" || savedLang === "te") {
      setLangState(savedLang);
    }
  }, []);

  const setLang = (nextLang: Language) => {
    setLangState(nextLang);
    localStorage.setItem("rr_lang", nextLang);
  };

  const t = (key: string): string => DICTIONARY[lang][key] ?? DICTIONARY.en[key] ?? key;

  return (
    <AppContext.Provider
      value={{ lang, setLang, t, user, setAuthSession, logout }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useAppContext must be used inside LanguageProvider");
  }
  return ctx;
}
