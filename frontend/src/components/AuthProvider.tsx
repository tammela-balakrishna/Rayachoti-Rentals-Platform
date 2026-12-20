"use client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createClient, authConfigured } from "@/lib/supabase/client";
import { clearLegacy, isEmailCodeSession } from "@/lib/auth";
import { clearPushForLogout } from "@/lib/push";
import { getApiBaseUrl } from "@/lib/api";
import type { UserPublic } from "@/lib/types";
interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  acceptProfile: (profile: UserPublic) => void;
  logout: () => Promise<void>;
}
const AuthContext = createContext<AuthContextValue | undefined>(undefined);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);
  const generation = useRef(0);
  useEffect(() => {
    clearLegacy();
    if (!authConfigured) {
      setLoading(false);
      return;
    }
    let active = true;
    let identity: string | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | undefined;
    const sub = createClient().auth.onAuthStateChange((event, session) => {
      if (timer) clearTimeout(timer);
      controller?.abort();
      const version = ++generation.current;
      if (!session || event === "SIGNED_OUT") {
        identity = null;
        setUser(null);
        setLoading(false);
        return;
      }
      if (isEmailCodeSession(session.access_token)) {
        identity = null;
        setUser(null);
        setLoading(false);
        return;
      }
      if (identity !== session.user.id || event === "PASSWORD_RECOVERY") {
        identity = session.user.id;
        setUser(null);
        setLoading(true);
      }
      timer = setTimeout(async () => {
        controller = new AbortController();
        try {
          const res = await fetch(getApiBaseUrl() + "/api/v1/auth/me", {
            headers: { Authorization: "Bearer " + session.access_token },
            cache: "no-store",
            signal: controller.signal,
          });
          const profile = res.ok ? ((await res.json()) as UserPublic) : null;
          if (active && generation.current === version) setUser(profile);
        } catch {
          if (active && generation.current === version) setUser(null);
        } finally {
          if (active && generation.current === version) setLoading(false);
        }
      }, 0);
    }).data.subscription;
    return () => {
      active = false;
      generation.current++;
      controller?.abort();
      if (timer) clearTimeout(timer);
      sub.unsubscribe();
    };
  }, []);
  const acceptProfile = useCallback((profile: UserPublic) => {
    generation.current++;
    setUser(profile);
    setLoading(false);
  }, []);
  const logout = useCallback(async () => {
    await clearPushForLogout();
    if (authConfigured) {
      const { error } = await createClient().auth.signOut({ scope: "local" });
      if (error) throw error;
    }
    clearLegacy();
    sessionStorage.removeItem("rr_email_verification");
    sessionStorage.removeItem("rr_migration");
    sessionStorage.removeItem("rr_verified_email");
    sessionStorage.removeItem("rr_property_return");
    sessionStorage.removeItem("rr_recent_public");
    generation.current++;
    setUser(null);
    setLoading(false);
  }, []);
  return (
    <AuthContext.Provider value={{ user, loading, acceptProfile, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is missing");
  return context;
}
