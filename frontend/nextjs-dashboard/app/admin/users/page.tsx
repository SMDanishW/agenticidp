"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { deleteUser, listUsers, updateUser, type AdminUser } from "@/lib/api";
import { isAdmin, isAuthenticated } from "@/lib/auth";

export default function UsersPage() {
  const router = useRouter();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) { router.push("/login"); return; }
    if (!isAdmin()) { router.push("/"); return; }
    listUsers().then(setUsers).finally(() => setLoading(false));
  }, []);

  const toggleRole = async (user: AdminUser) => {
    setActing(user.id);
    setError(null);
    try {
      const updated = await updateUser(user.id, {
        role: user.role === "admin" ? "user" : "admin",
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to update user");
    } finally {
      setActing(null);
    }
  };

  const toggleActive = async (user: AdminUser) => {
    setActing(user.id);
    setError(null);
    try {
      const updated = await updateUser(user.id, { is_active: !user.is_active });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to update user");
    } finally {
      setActing(null);
    }
  };

  const handleDelete = async (user: AdminUser) => {
    if (!confirm(`Delete user "${user.email}" permanently?`)) return;
    setActing(user.id);
    setError(null);
    try {
      await deleteUser(user.id);
      setUsers((prev) => prev.filter((u) => u.id !== user.id));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to delete user");
    } finally {
      setActing(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">User Management</h1>
        <p className="text-slate-400 text-sm mt-1">Manage accounts, roles, and access.</p>
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      {loading ? (
        <p className="text-slate-400 text-sm animate-pulse">Loading…</p>
      ) : (
        <div className="bg-card border border-border rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-slate-400 text-xs">
                <th className="text-left px-4 py-3">Email</th>
                <th className="text-left px-4 py-3">Role</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3">Joined</th>
                <th className="text-right px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-border last:border-0 hover:bg-slate-800/30">
                  <td className="px-4 py-3 text-slate-200 font-mono text-xs">{u.email}</td>
                  <td className="px-4 py-3">
                    <span className={`text-xs px-2 py-0.5 rounded ${
                      u.role === "admin"
                        ? "bg-indigo-900 text-indigo-300"
                        : "bg-slate-700 text-slate-300"
                    }`}>
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-xs ${u.is_active ? "text-emerald-400" : "text-slate-500"}`}>
                      {u.is_active ? "Active" : "Suspended"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-400 text-xs">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      <button
                        disabled={acting === u.id}
                        onClick={() => toggleRole(u)}
                        className="text-xs text-slate-400 hover:text-slate-200 disabled:opacity-40 px-2 py-1 rounded border border-slate-700 hover:border-slate-500 transition-colors"
                      >
                        {u.role === "admin" ? "Make user" : "Make admin"}
                      </button>
                      <button
                        disabled={acting === u.id}
                        onClick={() => toggleActive(u)}
                        className="text-xs text-slate-400 hover:text-slate-200 disabled:opacity-40 px-2 py-1 rounded border border-slate-700 hover:border-slate-500 transition-colors"
                      >
                        {u.is_active ? "Suspend" : "Activate"}
                      </button>
                      <button
                        disabled={acting === u.id}
                        onClick={() => handleDelete(u)}
                        className="text-xs text-red-400 hover:text-red-300 disabled:opacity-40 px-2 py-1 rounded border border-red-900 hover:border-red-700 transition-colors"
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
