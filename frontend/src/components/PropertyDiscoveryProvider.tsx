"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useAuth } from "./AuthProvider";
import { clientApiFetch } from "@/lib/api";

export const MAX_COMPARE = 3;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const COMPARE_KEY = "rr_compare_ids";
const SAVED_API = "/api/v1/saved-properties";

type SavedState = { owner: string | null; ids: string[]; ready: boolean; failed: boolean };
type Discovery = {
  savedIds: string[];
  savedReady: boolean;
  savedFailed: boolean;
  saving: boolean;
  refreshSaved: () => void;
  setSaved: (propertyId: string, save: boolean) => Promise<void>;
  comparisonIds: string[];
  compareReady: boolean;
  toggleCompare: (id: string) => void;
  clearCompare: () => void;
};

const Context = createContext<Discovery | null>(null);

export function PropertyDiscoveryProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const owner = user?.role === "tenant" ? user.id : null;
  const [snapshot, setSnapshot] = useState<SavedState>({ owner: null, ids: [], ready: false, failed: false });
  const [revision, setRevision] = useState(0);
  const abortRef = useRef<AbortController | null>(null);
  const mutation = useRef<AbortController | null>(null);
  const [savingOwner, setSavingOwner] = useState<string | null>(null);
  const [comparisonIds, setComparisonIds] = useState<string[]>([]);
  const [compareReady, setCompareReady] = useState(false);

  useEffect(() => {
    try {
      const value: unknown = JSON.parse(sessionStorage.getItem(COMPARE_KEY) ?? "[]");
      if (Array.isArray(value)) setComparisonIds([...new Set(value.filter((v): v is string => typeof v === "string" && UUID.test(v)))].slice(0, MAX_COMPARE));
    } catch { /* storage unavailable: comparison still works in memory */ }
    setCompareReady(true);
  }, []);
  useEffect(() => {
    if (compareReady) {
      try { sessionStorage.setItem(COMPARE_KEY, JSON.stringify(comparisonIds)); } catch { /* no storage */ }
    }
  }, [comparisonIds, compareReady]);

  useEffect(() => {
    setSnapshot({ owner, ids: [], ready: false, failed: false });
    if (!owner) return;
    const controller = new AbortController();
    abortRef.current = controller;
    clientApiFetch<string[]>(SAVED_API + "/ids", { cache: "no-store", signal: controller.signal })
      .then(ids => {
        if (controller.signal.aborted) return;
        if (!Array.isArray(ids) || !ids.every(id => typeof id === "string")) throw new Error("Invalid shortlist response");
        setSnapshot({ owner, ids, ready: true, failed: false });
      })
      .catch(() => {
        if (!controller.signal.aborted) setSnapshot({ owner, ids: [], ready: false, failed: true });
      });
    return () => {
      controller.abort();
      mutation.current?.abort();
      mutation.current = null;
      setSavingOwner(null);
    };
  }, [owner, revision]);

  async function setSaved(propertyId: string, save: boolean) {
    if (!owner || snapshot.owner !== owner || !snapshot.ready || mutation.current || abortRef.current?.signal.aborted) return;
    const controller = new AbortController();
    mutation.current = controller;
    setSavingOwner(owner);
    try {
      const result = await clientApiFetch<{ property_id: string; saved: boolean }>(SAVED_API + "/" + encodeURIComponent(propertyId),
        { method: save ? "PUT" : "DELETE", signal: controller.signal, cache: "no-store" });
      if (controller.signal.aborted) return;
      if (result.property_id !== propertyId || result.saved !== save) throw new Error("Unexpected shortlist response");
      setSnapshot(prev => prev.owner !== owner ? prev : {
        ...prev, ids: save ? [propertyId, ...prev.ids.filter(id => id !== propertyId)] : prev.ids.filter(id => id !== propertyId),
      });
    } finally {
      if (mutation.current === controller) {
        mutation.current = null;
        setSavingOwner(null);
      }
    }
  }

  function toggleCompare(id: string) {
    if (!UUID.test(id)) return;
    setComparisonIds(ids => ids.includes(id) ? ids.filter(v => v !== id) : ids.length < MAX_COMPARE ? [...ids, id] : ids);
  }
  const ownSnapshot = owner !== null && snapshot.owner === owner;
  return <Context.Provider value={{
    savedIds: ownSnapshot ? snapshot.ids : [],
    savedReady: ownSnapshot && snapshot.ready,
    savedFailed: ownSnapshot && snapshot.failed,
    saving: owner !== null && savingOwner === owner,
    refreshSaved: () => setRevision(v => v + 1),
    setSaved, comparisonIds, compareReady, toggleCompare, clearCompare: () => setComparisonIds([]),
  }}>{children}</Context.Provider>;
}

export function useDiscovery() {
  const context = useContext(Context);
  if (!context) throw new Error("PropertyDiscoveryProvider is missing");
  return context;
}
