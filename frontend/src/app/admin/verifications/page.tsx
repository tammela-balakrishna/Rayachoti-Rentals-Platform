"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ShieldCheck, XCircle } from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import type { FieldVerificationTask } from "@/lib/types";

export default function AdminVerificationsPage() {
  const { user } = useAppContext();
  const [tasks, setTasks] = useState<FieldVerificationTask[]>([]);
  const [notesById, setNotesById] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadTasks = useCallback(async () => {
    if (!user || (user.role !== "admin" && user.role !== "field_agent")) return;
    try {
      const data = await clientApiFetch<FieldVerificationTask[]>(
        "/api/v1/admin/verifications"
      );
      setTasks(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load queue.");
    }
  }, [user]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const handleDecision = async (
    id: string,
    status: "Visited" | "Verified" | "Rejected"
  ) => {
    setError(null);
    setMessage(null);
    try {
      await clientApiFetch(`/api/v1/admin/verifications/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          visit_notes:
            notesById[id] || `Marked ${status} by Bala Tech field team.`,
        }),
      });
      setMessage(`Verification task updated to ${status}.`);
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task.");
    }
  };

  if (!user || (user.role !== "admin" && user.role !== "field_agent")) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-card">
        <ShieldCheck className="mx-auto h-10 w-10 text-emerald-600" />
        <h1 className="mt-3 text-lg font-extrabold text-slate-900">
          Field Agent &amp; Admin Console
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Restricted to Bala Tech IT Solution field executives and
          administrators.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">{user.role==="admin"&&<Link href="/market-intelligence" className="inline-flex rounded-xl border px-4 py-2 font-semibold text-emerald-800">Market intelligence / మార్కెట్ విశ్లేషణ</Link>}<Link href="/reports" className="inline-flex rounded-xl border px-4 py-2 font-semibold text-emerald-800">Community vacancy reports / ఖాళీ ఆస్తులు</Link>
      <div className="rounded-3xl bg-gradient-to-r from-emerald-900 to-brand-900 p-4 text-white shadow-lg sm:p-8">
        <p className="text-xs font-bold uppercase tracking-wider text-emerald-300">
          Bala Tech Operations
        </p>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-4xl">
          Assisted Field Plan Verification Queue
        </h1>
        <p className="mt-1 text-sm text-emerald-100">
          Inspect physical properties in Rayachoti and grant the official Bala
          Tech Verified badge.
        </p>
      </div>

      {message && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700">
          {error}
        </div>
      )}

      <div className="space-y-4">
        {tasks.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-500">
            No Assisted Field Plan requests in the queue.
          </div>
        ) : (
          tasks.map((task) => (
            <div
              key={task.id}
              className="rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-card"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <span
                    className={`inline-block rounded-full px-3 py-1 text-xs font-bold ${
                      task.status === "Verified"
                        ? "bg-emerald-50 text-emerald-700"
                        : task.status === "Rejected"
                          ? "bg-red-50 text-red-700"
                          : "bg-saffron-100 text-saffron-700"
                    }`}
                  >
                    {task.status}
                  </span>
                  <p className="mt-2 break-words [overflow-wrap:anywhere] text-base font-extrabold text-slate-900">
                    {task.property_title || `Property ${task.property_id}`}
                  </p>
                  <p className="break-words [overflow-wrap:anywhere] text-xs font-medium text-slate-500">
                    {task.property_neighborhood || "Rayachoti"}
                    {task.assigned_agent_name
                      ? ` • Assigned to ${task.assigned_agent_name}`
                      : ""}
                  </p>
                </div>
                <span className="break-words [overflow-wrap:anywhere] text-xs font-medium text-slate-500">
                  Requested{" "}
                  {new Date(task.created_at).toLocaleDateString("en-IN")}
                </span>
              </div>

              <textarea
                rows={2}
                value={notesById[task.id] ?? task.visit_notes ?? ""}
                onChange={(e) =>
                  setNotesById((prev) => ({
                    ...prev,
                    [task.id]: e.target.value,
                  }))
                }
                placeholder="Field visit notes (owner ID verified, photos captured, water/parking checked)..."
                className="mt-4 w-full rounded-2xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
              />

              <div className="mt-4 flex flex-wrap gap-2.5">
                <button
                  type="button"
                  disabled={user.role === "field_agent" && !["Assigned","Visited"].includes(task.status)}
                  onClick={() => handleDecision(task.id, user.role === "field_agent" ? "Visited" : "Verified")}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {user.role === "field_agent" ? "Record visit" : "Approve & Mark Verified"}
                </button>
                {user.role === "admin" && <button
                  type="button"
                  onClick={() => handleDecision(task.id, "Rejected")}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-red-200 px-4 py-2 text-xs font-bold text-red-700 transition hover:bg-red-50"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject
                </button>}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
