"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Gauge,
  GitBranch,
  TrendingDown,
  ShieldCheck,
  Upload,
  Zap,
  Shield,
  ClipboardList,
} from "lucide-react";
import { fetchAPI } from "@/lib/api";

export default function Sidebar() {
  const pathname = usePathname();
  const [newFlagsCount, setNewFlagsCount] = useState<number | null>(null);

  useEffect(() => {
    fetchAPI("/theft/stats")
      .then((data) => {
        if (data?.new != null) setNewFlagsCount(data.new);
      })
      .catch(() => {
        // silently ignore if theft API not ready
      });
  }, []);

  const navItems = [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/meters", label: "Meters", icon: Gauge },
    { href: "/feeders", label: "Feeders", icon: GitBranch },
    { href: "/losses", label: "Losses", icon: TrendingDown },
    { href: "/quality", label: "Data Quality", icon: ShieldCheck },
    {
      href: "/theft",
      label: "Theft Detection",
      icon: Shield,
      badge: newFlagsCount != null && newFlagsCount > 0 ? newFlagsCount : null,
      badgeColor: "bg-red-500",
    },
    { href: "/inspection", label: "Inspection Queue", icon: ClipboardList },
    { href: "/ingest", label: "Upload Data", icon: Upload },
  ];

  return (
    <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col min-h-screen shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-3 px-6 py-5 border-b border-slate-700">
        <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-indigo-600">
          <Zap size={20} className="text-white" />
        </div>
        <div>
          <p className="text-lg font-bold tracking-tight leading-none">
            GridLens
          </p>
          <p className="text-xs text-slate-400 mt-0.5">AMISP Analytics</p>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map(({ href, label, icon: Icon, badge, badgeColor }) => {
          const active =
            pathname === href || (href !== "/dashboard" && pathname.startsWith(href));
          return (
            <Link
              key={href}
              href={href}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-indigo-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Icon size={18} />
              <span className="flex-1">{label}</span>
              {badge != null && (
                <span
                  className={`inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-xs font-bold text-white ${badgeColor ?? "bg-red-500"}`}
                >
                  {badge}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-6 py-4 border-t border-slate-700">
        <p className="text-xs text-slate-500">© 2024 GridLens</p>
      </div>
    </aside>
  );
}
