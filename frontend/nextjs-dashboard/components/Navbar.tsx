"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { clearToken, isAdmin, isAuthenticated } from "@/lib/auth";

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [authed, setAuthed] = useState(false);
  const [admin, setAdmin] = useState(false);

  useEffect(() => {
    setAuthed(isAuthenticated());
    setAdmin(isAdmin());
  }, [pathname]);

  const navLink = (href: string, label: string) => (
    <Link
      href={href}
      className={`text-sm px-3 py-1.5 rounded transition-colors ${
        pathname === href
          ? "bg-slate-700 text-slate-100"
          : "text-slate-400 hover:text-slate-200"
      }`}
    >
      {label}
    </Link>
  );

  const logout = () => {
    clearToken();
    router.push("/login");
  };

  return (
    <nav className="border-b border-border bg-card px-6 py-3 flex items-center gap-4">
      <Link href="/" className="text-indigo-400 font-bold text-base mr-4">
        AgenticIDP
      </Link>
      {navLink("/", "Upload")}
      {navLink("/review", "Review Queue")}
      {admin && navLink("/admin/users", "Users")}
      <div className="ml-auto flex items-center gap-2">
        {admin && (
          <span className="text-xs text-indigo-400 border border-indigo-800 rounded px-2 py-0.5">
            admin
          </span>
        )}
        {authed && (
          <button
            onClick={logout}
            className="text-xs text-slate-400 hover:text-slate-200 px-3 py-1.5"
          >
            Sign out
          </button>
        )}
      </div>
    </nav>
  );
}
