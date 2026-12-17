"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { DICTIONARY, type Language } from "@/lib/i18n";
import { getApiBaseUrl } from "@/lib/api";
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
  const [user, setUser] = useState<UserPublic | null>(null);

  useEffect(() => {
    const savedLang = localStorage.getItem("rr_lang");
    if (savedLang === "en" || savedLang === "te") {
      setLangState(savedLang);
    }
    const token = localStorage.getItem("rr_access_token");
    if (!token) {
      localStorage.removeItem("rr_user");
      localStorage.removeItem("rr_refresh_token");
      return;
    }
    let active = true;
    void (async () => {
      try {
        const res = await fetch(getApiBaseUrl() + "/api/v1/auth/me", {
          headers: { Authorization: "Bearer " + token },
          cache: "no-store",
        });
        if (!active || localStorage.getItem("rr_access_token") !== token) return;
        if (res.status === 401 || res.status === 403) {
          localStorage.removeItem("rr_access_token");
          localStorage.removeItem("rr_refresh_token");
          localStorage.removeItem("rr_user");
          setUser(null);
        } else if (res.ok) {
          const profile: UserPublic = await res.json();
          if (!active || localStorage.getItem("rr_access_token") !== token) return;
          localStorage.setItem("rr_user", JSON.stringify(profile));
          setUser(profile);
        }
      } catch {
        // Do not restore an unverified profile when the API is offline.
      }
    })();
    return () => { active = false; };
  }, []);

  const setLang = (nextLang: Language) => {
    setLangState(nextLang);
    localStorage.setItem("rr_lang", nextLang);
  };

  const setAuthSession = (
    accessToken: string,
    refreshToken: string,
    nextUser: UserPublic
  ) => {
    localStorage.setItem("rr_access_token", accessToken);
    localStorage.setItem("rr_refresh_token", refreshToken);
    localStorage.setItem("rr_user", JSON.stringify(nextUser));
    setUser(nextUser);
  };

  const logout = () => {
    localStorage.removeItem("rr_access_token");
    localStorage.removeItem("rr_refresh_token");
    localStorage.removeItem("rr_user");
    setUser(null);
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
