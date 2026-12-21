"use client";

import { ResponsiveDialog } from "@/components/ResponsiveDialog";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BadgeCheck,
  Building2,
  CheckCircle2,
  Pencil,
  Plus,
  Search,
  Shield,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAppContext } from "@/components/LanguageProvider";
import { clientApiFetch } from "@/lib/api";
import type {
  AdminOverview,
  AdminUserStats,
  FieldVerificationTask,
  UserRole,
} from "@/lib/types";

type RoleTab = "all" | UserRole;

const ROLE_LABELS: Record<UserRole, string> = {
  tenant: "Tenant",
  landlord: "Owner",
  field_agent: "Field Assistant",
  admin: "Admin",
};

const ROLE_BADGE_CLASS: Record<UserRole, string> = {
  tenant: "bg-sky-50 text-sky-700 ring-1 ring-sky-200",
  landlord: "bg-saffron-50 text-saffron-700 ring-1 ring-saffron-200",
  field_agent: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
  admin: "bg-brand-50 text-brand-700 ring-1 ring-brand-200",
};

export default function AdminDashboardPage() {
  const { user,lang } = useAppContext();
  const tr=(en:string,te:string)=>lang==="te"?te:en;

  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUserStats[]>([]);
  const [verifications, setVerifications] = useState<FieldVerificationTask[]>([]);
  const [activeSection, setActiveSection] = useState<"users" | "verifications">(
    "users"
  );
  const [roleTab, setRoleTab] = useState<RoleTab>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [usersPage,setUsersPage]=useState(1);
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Create user modal state
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newName, setNewName] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("field_agent");
  const [newVerified, setNewVerified] = useState(true);

  // Edit user modal state
  const [editingUser, setEditingUser] = useState<AdminUserStats | null>(null);
  const [editName, setEditName] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editRole, setEditRole] = useState<UserRole>("tenant");
  const [editVerified, setEditVerified] = useState(true);
  const [editPassword, setEditPassword] = useState("");

  const loadAdminData = useCallback(async () => {
    if (!user || user.role !== "admin") return;
    setLoading(true);
    try {
      const [overviewRes, usersRes, verRes] = await Promise.all([
        clientApiFetch<AdminOverview>("/api/v1/admin/overview"),
        clientApiFetch<AdminUserStats[]>("/api/v1/admin/users"),
        clientApiFetch<FieldVerificationTask[]>("/api/v1/admin/verifications"),
      ]);
      setOverview(overviewRes);
      setUsers(usersRes);
      setVerifications(verRes);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load admin console."
      );
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  const openEditUser = (u: AdminUserStats) => {
    setEditingUser(u);
    setEditName(u.name);
    setEditEmail(u.email || "");
    setEditRole(u.role);
    setEditVerified(u.is_phone_verified);
    setEditPassword("");
    setError(null);
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      const created = await clientApiFetch<AdminUserStats>(
        "/api/v1/admin/users",
        {
          method: "POST",
          body: JSON.stringify({
            name: newName,
            phone: newPhone.trim() || null,
            email: newEmail.trim() || null,
            password: newPassword,
            role: newRole,
            is_phone_verified: Boolean(newPhone.trim()) && newVerified,
          }),
        }
      );
      setFeedback(
        `Created ${ROLE_LABELS[created.role]} account for ${created.name} (${created.phone || created.email || "no mobile"}).`
      );
      setShowCreateModal(false);
      setNewName("");
      setNewPhone("");
      setNewEmail("");
      setNewPassword("");
      setNewRole("field_agent");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create user.");
    }
  };

  const handleSaveUserEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    setError(null);
    setFeedback(null);
    try {
      const payload: Record<string, unknown> = {
        name: editName.trim(),
        role: editRole,
        is_phone_verified: editVerified,
      };
      if ((editEmail.trim() || null) !== editingUser.email) payload.email = editEmail.trim() || null;
      if (editPassword.trim()) {
        payload.new_password = editPassword.trim();
      }
      const updated = await clientApiFetch<AdminUserStats>(
        `/api/v1/admin/users/${editingUser.id}`,
        {
          method: "PATCH",
          body: JSON.stringify(payload),
        }
      );
      setEditingUser(null);
      setFeedback(`Updated user "${updated.name}".`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update user.");
    }
  };

  const handleQuickRoleChange = async (target: AdminUserStats, role: UserRole) => {
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch(`/api/v1/admin/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      setFeedback(`Changed ${target.name} to ${ROLE_LABELS[role]}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Role update failed.");
    }
  };

  const handleTogglePhoneVerified = async (target: AdminUserStats) => {
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch(`/api/v1/admin/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_phone_verified: !target.is_phone_verified }),
      });
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status.");
    }
  };

  const handleDeleteUser = async (target: AdminUserStats) => {
    if (
      !window.confirm(
        `${target.is_active === false ? "Restore" : "Suspend"} ${target.name}? Existing listings, payments and history will be preserved.`
      )
    ) {
      return;
    }
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch(`/api/v1/admin/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({is_active: target.is_active === false}),
      });
      setFeedback(`${target.is_active === false ? "Restored" : "Suspended"} user ${target.name}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete user.");
    }
  };

  const handleAssignAgent = async (
    verificationId: string,
    agentId: string
  ) => {
    if (!agentId) return;
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch(`/api/v1/admin/verifications/${verificationId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: "Assigned",
          assigned_agent_id: agentId,
        }),
      });
      setFeedback("Assigned field assistant to verification visit.");
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assignment failed.");
    }
  };

  const handleVerificationDecision = async (
    verificationId: string,
    status: "Verified" | "Rejected"
  ) => {
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch(`/api/v1/admin/verifications/${verificationId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          visit_notes: `Marked ${status} by Bala Tech Admin.`,
        }),
      });
      setFeedback(`Verification updated to ${status}.`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  };

  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-card">
        <Shield className="mx-auto h-10 w-10 text-brand-700" />
        <h1 className="mt-3 text-xl font-extrabold text-slate-900">
          Admin Console Restricted
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Sign in as a Bala Tech Admin to manage Field Assistants, Property
          Owners, and Tenants.
        </p>
        <Link
          href="/login"
          className="mt-5 inline-flex rounded-xl bg-brand-700 px-6 py-2.5 text-sm font-bold text-white hover:bg-brand-600"
        >
          Go to Login
        </Link>
      </div>
    );
  }

  const fieldAssistants = users.filter((u) => u.role === "field_agent");
  const filteredUsers = users.filter((u) => {
    if (roleTab !== "all" && u.role !== roleTab) return false;
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      u.name.toLowerCase().includes(q) ||
      (u.phone || "").toLowerCase().includes(q) ||
      (u.email || "").toLowerCase().includes(q)
    );
  });

  const userPages=Math.max(1,Math.ceil(filteredUsers.length/20));const currentUsersPage=Math.min(usersPage,userPages);

  return (
    <div className="space-y-5 sm:space-y-8">
      <nav aria-label="Rental operations" className="flex flex-wrap gap-2 xl:hidden">
        <Link href="/admin/operations" className="inline-flex min-h-11 items-center rounded-xl border bg-white px-4 py-2 text-sm font-semibold text-emerald-800">System health &amp; audit</Link>
        <Link href="/market-intelligence" className="inline-flex min-h-11 items-center rounded-xl border bg-white px-4 py-2 text-sm font-semibold text-emerald-800">Market intelligence / మార్కెట్ విశ్లేషణ</Link>
        <Link href="/reports" className="inline-flex min-h-11 items-center rounded-xl border bg-white px-4 py-2 text-sm font-semibold text-emerald-800">Community reports / సమాజ నివేదికలు</Link>
      </nav>
      {/* Header Banner */}
      <div className="rounded-2xl bg-brand-900 p-4 text-white sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-saffron-400">
              Bala Tech IT Solution • Super Admin
            </p>
            <h1 className="mt-1 break-words text-2xl font-extrabold tracking-tight sm:text-4xl">
              {tr("Admin Users & Operations Dashboard","అడ్మిన్ వినియోగదారులు మరియు నిర్వహణ డాష్‌బోర్డ్")}
            </h1>
            <p className="mt-1 text-sm text-brand-100">
              Manage Field Assistants, Property Owners, Tenants, and Assisted
              Field Verifications across Rayachoti.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setNewRole("field_agent");
                setShowCreateModal(true);
              }}
              className="inline-flex flex-wrap items-center gap-1.5 rounded-full bg-saffron-500 px-4 py-2 text-xs font-extrabold text-slate-950 shadow transition hover:bg-saffron-400"
            >
              <Plus className="h-4 w-4" />
              Add Field Assistant / User
            </button>
            <Link
              href="/dashboard"
              className="inline-flex flex-wrap items-center gap-1.5 rounded-full border border-white/25 bg-white/10 px-4 py-2 text-xs font-bold text-white hover:bg-white/20"
            >
              <Building2 className="h-3.5 w-3.5" />
              Edit Properties
            </Link>
          </div>
        </div>

        {/* KPI Strip */}
        <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-3 sm:gap-3 xl:grid-cols-6">
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-brand-100">{tr("Total Users","మొత్తం వినియోగదారులు")}</p>
            <p className="mt-1 text-2xl font-extrabold">
              {overview?.total_users ?? "—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-emerald-200">{tr("Field Assistants","ఫీల్డ్ సహాయకులు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-emerald-300">
              {overview?.field_agents_count ?? "—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-saffron-100">{tr("Property Owners","ఆస్తి యజమానులు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-saffron-400">
              {overview?.landlords_count ?? "—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-sky-100">{tr("Tenants","అద్దెదారులు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-sky-300">
              {overview?.tenants_count ?? "—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-brand-100">{tr("Total Properties","మొత్తం ఆస్తులు")}</p>
            <p className="mt-1 text-2xl font-extrabold">
              {overview?.total_properties ?? "—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-[11px] text-amber-100">{tr("Pending Visits","పెండింగ్ సందర్శనలు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-amber-300">
              {overview?.pending_verifications ?? "—"}
            </p>
          </div>
        </div>
      </div>

      {feedback && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700">
          {error}
        </div>
      )}

      {/* Primary Section Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="grid w-full grid-cols-2 gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm sm:inline-flex sm:w-auto">
          <button
            type="button"
            onClick={() => setActiveSection("users")}
            className={`flex min-h-11 min-w-0 items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-center text-xs font-bold transition sm:px-4 ${
              activeSection === "users"
                ? "bg-brand-700 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Users className="h-3.5 w-3.5" />
            {tr("Manage Users","వినియోగదారుల నిర్వహణ")} ({users.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveSection("verifications")}
            className={`flex min-h-11 min-w-0 items-center justify-center gap-1.5 rounded-xl px-2 py-2 text-center text-xs font-bold transition sm:px-4 ${
              activeSection === "verifications"
                ? "bg-emerald-600 text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            {tr("Assign Field Assistants","ఫీల్డ్ సహాయకుల కేటాయింపు")} ({verifications.length})
          </button>
        </div>
      </div>

      {activeSection==="users"&&userPages>1&&<nav className="flex flex-wrap items-center gap-2" aria-label={tr("User pages","వినియోగదారు పేజీలు")}><button type="button" className="rr-button rr-outline" disabled={currentUsersPage===1} onClick={()=>setUsersPage(currentUsersPage-1)}>{tr("Previous","వెనుకకు")}</button><span>{currentUsersPage} / {userPages}</span><button type="button" className="rr-button rr-outline" disabled={currentUsersPage===userPages} onClick={()=>setUsersPage(currentUsersPage+1)}>{tr("Next","తదుపరి")}</button></nav>}
      {activeSection === "users" ? (
        <section className="space-y-4">
          {/* Role Filter Pills + Search */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: "all", label: "All Users" },
                  { id: "field_agent", label: "Field Assistants" },
                  { id: "landlord", label: "Owners" },
                  { id: "tenant", label: "Tenants" },
                  { id: "admin", label: "Admins" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => {setRoleTab(tab.id);setUsersPage(1);}}
                  className={`min-h-10 rounded-full px-3.5 py-1.5 text-xs font-bold transition ${
                    roleTab === tab.id
                      ? "bg-slate-900 text-white"
                      : "bg-stone-100 text-slate-600 hover:bg-stone-200"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => (setSearchQuery(e.target.value),setUsersPage(1))}
                aria-label={tr("Search users","వినియోగదారులను వెతకండి")}
                placeholder={tr("Search name, phone, email...","పేరు, ఫోన్, ఇమెయిల్ వెతకండి...")}
                className="w-full rounded-full border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
              />
            </div>
          </div>

          {loading ? (
            <div className="h-40 animate-pulse rounded-3xl bg-stone-200" />
          ) : filteredUsers.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-500">
              {tr("No users match this role or search filter.","ఈ పాత్ర లేదా శోధనకు వినియోగదారులు లేరు.")}
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {filteredUsers.slice((currentUsersPage-1)*20,currentUsersPage*20).map((u) => {
                const isSelf = u.id === user.id;
                return (
                  <div
                    key={u.id}
                    className="flex min-w-0 flex-col justify-between rounded-3xl border border-slate-200 bg-white p-4 sm:p-5 shadow-card"
                  >
                    <div>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-3">
                          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-50 text-base font-extrabold text-brand-700">
                            {u.name.charAt(0).toUpperCase()}
                          </div>
                          <div>
                            <h3 className="break-words [overflow-wrap:anywhere] text-base font-extrabold text-slate-900">
                              {u.name}{" "}
                              {isSelf && (
                                <span className="ml-1 text-[11px] font-semibold text-brand-600">
                                  (You)
                                </span>
                              )}
                            </h3>
                            <p className="break-words [overflow-wrap:anywhere] text-xs font-medium text-slate-500">
                              {[u.phone, u.email].filter(Boolean).join(" • ")}
                            </p>
                          </div>
                        </div>

                        <span
                          className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                            ROLE_BADGE_CLASS[u.role]
                          }`}
                        >
                          {ROLE_LABELS[u.role]}
                        </span>
                      </div>

                      {/* Role-specific stats */}
                      <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
                        <button
                          type="button"
                          disabled={!u.phone}
                          onClick={() => handleTogglePhoneVerified(u)}
                          className={`inline-flex min-h-10 items-center gap-1 rounded-full px-2.5 py-1 font-semibold transition ${
                            u.is_phone_verified
                              ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                              : "bg-stone-100 text-slate-600 hover:bg-stone-200"
                          }`}
                          title={tr("Click to toggle phone verification","ఫోన్ ధృవీకరణ స్థితిని మార్చండి")}
                        >
                          <UserCheck className="h-3.5 w-3.5" />
                          {!u.phone ? tr("No mobile required","మొబైల్ అవసరం లేదు") : u.is_phone_verified
                            ? tr("Phone Verified","ఫోన్ ధృవీకరించారు")
                            : tr("Unverified Phone","ఫోన్ ధృవీకరించలేదు")}
                        </button>

                        {u.role === "landlord" && (
                          <span className="rounded-full bg-stone-100 px-2.5 py-1 font-semibold text-slate-700">
                            {u.property_count} Listings
                          </span>
                        )}
                        {u.role === "tenant" && (
                          <span className="rounded-full bg-stone-100 px-2.5 py-1 font-semibold text-slate-700">
                            {u.inquiry_count} Inquiries
                          </span>
                        )}
                        {u.role === "field_agent" && (
                          <span className="rounded-full bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-800">
                            {u.assigned_verification_count} Assigned Visits
                          </span>
                        )}
                        <span className="rounded-full bg-stone-100 px-2.5 py-1 font-medium text-slate-500">
                          Lang: {u.preferred_lang.toUpperCase()}
                        </span>
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-100 pt-3.5">
                      <div className="flex min-w-0 flex-wrap items-center gap-2">
                        <label className="text-[11px] font-bold text-slate-500">
                          Role:
                        </label>
                        <select
                          value={u.role}
                          disabled={isSelf || !u.phone}
                          onChange={(e) =>
                            handleQuickRoleChange(u, e.target.value as UserRole)
                          }
                          className="min-h-10 rounded-full border border-slate-200 bg-canvas px-3 py-1 text-xs font-semibold text-slate-800 disabled:opacity-60"
                        >
                          <option value="tenant">Tenant</option>
                          <option value="landlord">Owner (Landlord)</option>
                          <option value="field_agent">Field Assistant</option>
                          <option value="admin">Admin</option>
                        </select>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => openEditUser(u)}
                          className="inline-flex min-h-10 items-center gap-1 rounded-full border border-slate-200 bg-canvas px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-brand-50 hover:text-brand-700"
                        >
                          <Pencil className="h-3 w-3" /> {tr("Edit","మార్చండి")}
                        </button>
                        {!isSelf && (
                          <button
                            type="button"
                            onClick={() => handleDeleteUser(u)}
                            className="inline-flex min-h-10 items-center gap-1 rounded-full border border-red-200 bg-white px-3 py-1.5 text-xs font-bold text-red-600 hover:bg-red-50"
                          >
                            <Trash2 className="h-3 w-3" /> {u.is_active === false ? tr("Restore","పునరుద్ధరించండి") : tr("Suspend","నిలిపివేయండి")}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      ) : (
        <section className="space-y-4">
          {verifications.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-500">
              {tr("No Assisted Field Plan verification tasks right now.","ప్రస్తుతం సహాయక ప్లాన్ తనిఖీ పనులు లేవు.")}
            </div>
          ) : (
            verifications.map((task) => (
              <div
                key={task.id}
                className="min-w-0 rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-card"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-bold ${
                          task.status === "Verified"
                            ? "bg-emerald-50 text-emerald-700"
                            : task.status === "Rejected"
                              ? "bg-red-50 text-red-700"
                              : "bg-saffron-100 text-saffron-700"
                        }`}
                      >
                        {task.status}
                      </span>
                      {task.assigned_agent_name && (
                        <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-bold text-brand-700">
                          Assigned: {task.assigned_agent_name}
                        </span>
                      )}
                    </div>
                    <h3 className="mt-2 break-words [overflow-wrap:anywhere] text-base font-extrabold text-slate-900">
                      {task.property_title || `Property ${task.property_id}`}
                    </h3>
                    <p className="break-words [overflow-wrap:anywhere] text-xs font-medium text-slate-500">
                      {task.property_neighborhood || "Rayachoti"} • Requested{" "}
                      {new Date(task.created_at).toLocaleDateString("en-IN")}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={task.assigned_agent_id || ""}
                      onChange={(e) =>
                        handleAssignAgent(task.id, e.target.value)
                      }
                      className="rounded-full border border-slate-200 bg-canvas px-3.5 py-2 text-xs font-bold text-slate-800"
                    >
                      <option value="">Assign Field Assistant...</option>
                      {fieldAssistants.map((agent) => (
                        <option key={agent.id} value={agent.id}>
                          {agent.name} ({agent.phone})
                        </option>
                      ))}
                    </select>

                    <button
                      type="button"
                      onClick={() =>
                        handleVerificationDecision(task.id, "Verified")
                      }
                      className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Verify
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </section>
      )}

      {/* Create User Modal */}
      {showCreateModal && (
        <ResponsiveDialog title="Add New Platform User" onClose={() => setShowCreateModal(false)}>
          <div className="min-w-0 p-4 sm:p-6">
            <div className="flex items-center justify-between border-b border-stone-100 pb-3">
              <h2 className="text-lg font-extrabold text-slate-900">
                Add New Platform User
              </h2>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                aria-label="Close modal"
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 hover:bg-stone-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleCreateUser} className="mt-4 space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-700">Role</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as UserRole)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold"
                >
                  <option value="field_agent">Field Assistant</option>
                  <option value="landlord">Property Owner (Landlord)</option>
                  <option value="tenant">Tenant</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Mahesh Field Executive"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  {newRole === "admin" ? "Mobile number (optional)" : "10-Digit Mobile Number"}
                </label>
                <input
                  type="tel"
                  required={newRole !== "admin"}
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                  placeholder="9848055111"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Email (required for staff)
                </label>
                <input
                  type="email"
                  required={newRole==="admin"||newRole==="field_agent"}
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="assistant@balatech.in"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Temporary migration password (min 8 chars)
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                <input
                  type="checkbox"
                  disabled={!newPhone.trim()}
                  checked={Boolean(newPhone.trim()) && newVerified}
                  onChange={(e) => setNewVerified(e.target.checked)}
                />
                Mark mobile number as verified
              </label>

              <div className="flex flex-wrap justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="min-h-11 rounded-full border border-slate-200 px-4 py-2 text-xs font-bold text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="min-h-11 rounded-xl bg-brand-700 px-5 py-2 text-xs font-bold text-white hover:bg-brand-600"
                >
                  Create Account
                </button>
              </div>
            </form>
          </div>
        </ResponsiveDialog>
      )}

      {/* Edit User Modal */}
      {editingUser && (
        <ResponsiveDialog title="Edit User Account" onClose={() => setEditingUser(null)}>
          <div className="min-w-0 p-4 sm:p-6">
            <div className="flex items-center justify-between border-b border-stone-100 pb-3">
              <div>
                <h2 className="text-lg font-extrabold text-slate-900">
                  Edit User Account
                </h2>
                <p className="break-all text-xs text-slate-500">{editingUser.phone || editingUser.email}</p>
              </div>
              <button
                type="button"
                onClick={() => setEditingUser(null)}
                aria-label="Close modal"
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 hover:bg-stone-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveUserEdit} className="mt-4 space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Email (Optional)
                </label>
                <input
                  type="email"
                  value={editEmail}
                  onChange={(e) => setEditEmail(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">Role</label>
                <select
                  value={editRole}
                  disabled={editingUser.id === user.id || !editingUser.phone}
                  onChange={(e) => setEditRole(e.target.value as UserRole)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold disabled:opacity-60"
                >
                  <option value="tenant">Tenant</option>
                  <option value="landlord">Owner (Landlord)</option>
                  <option value="field_agent">Field Assistant</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Reset Password (Leave blank to keep existing)
                </label>
                <input
                  type="password"
                  minLength={6}
                  value={editPassword}
                  onChange={(e) => setEditPassword(e.target.value)}
                  placeholder="Optional new password"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                <input
                  type="checkbox"
                  disabled={!editingUser.phone}
                  checked={Boolean(editingUser.phone) && editVerified}
                  onChange={(e) => setEditVerified(e.target.checked)}
                />
                <BadgeCheck className="h-4 w-4 text-emerald-600" />
                Phone Verified
              </label>

              <div className="flex flex-wrap justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingUser(null)}
                  className="min-h-11 rounded-full border border-slate-200 px-4 py-2 text-xs font-bold text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="min-h-11 rounded-xl bg-brand-700 px-5 py-2 text-xs font-bold text-white hover:bg-brand-600"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </ResponsiveDialog>
      )}
    </div>
  );
}
