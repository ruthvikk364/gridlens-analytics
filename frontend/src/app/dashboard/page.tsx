"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import DataTable from "@/components/DataTable";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  Gauge,
  ShieldCheck,
  TrendingDown,
  AlertTriangle,
  Shield,
  ClipboardList,
  RefreshCw,
  MapPin,
} from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────

interface QualityOverview {
  total_meters: number;
  avg_quality_score: number;
  meters_below_80: number;
}

interface LossSummary {
  energy_input_kwh: number;
  energy_consumed_kwh: number;
  loss_kwh: number;
  atc_loss_pct: number;
}

interface LossTrendPoint {
  timestamp: string;
  loss_pct: number;
  loss_kwh?: number;
}

interface QualityIssue {
  meter_id: string;
  issue_type: string;
  severity: string;
  detected_at: string;
  [key: string]: unknown;
}

interface TheftStats {
  total_flags: number;
  new: number;
  confirmed: number;
  total_estimated_loss_inr: number;
}

interface DTRow {
  dt_id: string;
  dt_name: string;
  loss_kwh: number;
  loss_pct: number;
  contribution_pct: number;
}

interface FeederLocalize {
  feeder_id: string;
  feeder_name: string;
  loss_pct: number;
  loss_kwh: number;
  dts: DTRow[];
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function DashboardPage() {
  const router = useRouter();
  const [quality, setQuality] = useState<QualityOverview | null>(null);
  const [losses, setLosses] = useState<LossSummary | null>(null);
  const [trend, setTrend] = useState<LossTrendPoint[]>([]);
  const [issues, setIssues] = useState<QualityIssue[]>([]);
  const [theftStats, setTheftStats] = useState<TheftStats | null>(null);
  const [topDTs, setTopDTs] = useState<(DTRow & { feeder_name: string })[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const start = "2024-01-01T00:00:00Z";
    const end = "2024-12-31T23:59:59Z";

    Promise.allSettled([
      fetchAPI("/quality/overview"),
      fetchAPI("/losses/summary", { start, end }),
      fetchAPI("/losses/trend", { start, end, interval: "daily" }),
      fetchAPI("/quality/issues"),
      fetchAPI("/theft/stats"),
      fetchAPI("/losses/localize", { start, end }),
    ])
      .then(([qRes, lRes, tRes, iRes, tsRes, locRes]) => {
        if (qRes.status === "fulfilled") setQuality(qRes.value);
        if (lRes.status === "fulfilled") setLosses(lRes.value);
        if (tRes.status === "fulfilled")
          setTrend(Array.isArray(tRes.value) ? tRes.value : tRes.value?.data ?? []);
        if (iRes.status === "fulfilled")
          setIssues(Array.isArray(iRes.value) ? iRes.value : iRes.value?.issues ?? []);
        if (tsRes.status === "fulfilled") setTheftStats(tsRes.value);
        if (locRes.status === "fulfilled") {
          const feeders: FeederLocalize[] = Array.isArray(locRes.value)
            ? locRes.value
            : locRes.value?.feeders ?? [];
          // Flatten all DTs and pick top 3 by loss_pct
          const allDTs = feeders.flatMap((f) =>
            f.dts.map((dt) => ({ ...dt, feeder_name: f.feeder_name }))
          );
          const sorted = allDTs.sort((a, b) => b.loss_pct - a.loss_pct).slice(0, 3);
          setTopDTs(sorted);
        }
      })
      .catch(() => setError("Failed to load dashboard data"))
      .finally(() => setLoading(false));
  }, []);

  const issueColumns = [
    { key: "meter_id", header: "Meter ID" },
    { key: "issue_type", header: "Issue Type" },
    {
      key: "severity",
      header: "Severity",
      render: (row: QualityIssue) => (
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
            row.severity === "high"
              ? "bg-red-100 text-red-700"
              : row.severity === "medium"
              ? "bg-amber-100 text-amber-700"
              : "bg-green-100 text-green-700"
          }`}
        >
          {String(row.severity)}
        </span>
      ),
    },
    {
      key: "detected_at",
      header: "Detected At",
      render: (row: QualityIssue) =>
        row.detected_at
          ? new Date(String(row.detected_at)).toLocaleString("en-IN")
          : "-",
    },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full min-h-screen">
        <div className="text-slate-500 text-sm">Loading dashboard...</div>
      </div>
    );
  }

  const hasTheftAlerts = theftStats != null && theftStats.new > 0;

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
        <p className="text-sm text-slate-500 mt-1">
          Overview of your smart meter network
        </p>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-700">
          {error} — showing available data only.
        </div>
      )}

      {/* Theft Alert Banner */}
      {hasTheftAlerts && (
        <div className="rounded-xl border border-red-300 bg-red-50 px-5 py-4 flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-3 flex-1">
            <Shield size={20} className="text-red-600 shrink-0" />
            <div>
              <p className="text-sm font-bold text-red-800">
                {theftStats!.new} suspicious meter{theftStats!.new !== 1 ? "s" : ""} detected
              </p>
              <p className="text-xs text-red-600 mt-0.5">
                Estimated ₹{theftStats!.total_estimated_loss_inr.toLocaleString("en-IN")} at risk —
                review and confirm flags immediately
              </p>
            </div>
          </div>
          <button
            onClick={() => router.push("/theft")}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-semibold hover:bg-red-700 transition-colors shrink-0"
          >
            <Shield size={14} />
            Investigate Now
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Total Meters"
          value={quality?.total_meters ?? "—"}
          subtitle="Active smart meters"
          color="indigo"
          icon={<Gauge size={20} />}
        />
        <KPICard
          title="Avg Data Quality"
          value={
            quality?.avg_quality_score != null
              ? `${quality.avg_quality_score.toFixed(1)}%`
              : "—"
          }
          subtitle="Across all meters"
          color="green"
          icon={<ShieldCheck size={20} />}
        />
        <KPICard
          title="AT&C Loss"
          value={
            losses?.atc_loss_pct != null
              ? `${losses.atc_loss_pct.toFixed(2)}%`
              : "—"
          }
          subtitle="FY 2024"
          color={
            losses?.atc_loss_pct != null
              ? losses.atc_loss_pct > 20
                ? "red"
                : losses.atc_loss_pct > 10
                ? "amber"
                : "green"
              : "slate"
          }
          icon={<TrendingDown size={20} />}
        />
        <KPICard
          title="Meters Below Threshold"
          value={quality?.meters_below_80 ?? "—"}
          subtitle="Quality score < 80%"
          color={
            quality?.meters_below_80 != null && quality.meters_below_80 > 0
              ? "red"
              : "green"
          }
          icon={<AlertTriangle size={20} />}
        />
      </div>

      {/* Intelligence Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Top Loss Contributors */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-800">Top Loss Contributors</h2>
            <button
              onClick={() => router.push("/losses")}
              className="text-xs text-indigo-600 font-medium hover:text-indigo-800"
            >
              View all →
            </button>
          </div>
          {topDTs.length === 0 ? (
            <p className="text-sm text-slate-400">No localization data available.</p>
          ) : (
            <div className="space-y-3">
              {topDTs.map((dt, i) => {
                const barColor =
                  dt.loss_pct >= 20
                    ? "bg-red-500"
                    : dt.loss_pct >= 10
                    ? "bg-amber-500"
                    : "bg-green-500";
                return (
                  <div key={dt.dt_id}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-bold text-slate-400 shrink-0">#{i + 1}</span>
                        <div className="min-w-0">
                          <p className="font-semibold text-slate-700 truncate">{dt.dt_name}</p>
                          <div className="flex items-center gap-1 text-slate-400">
                            <MapPin size={10} />
                            <span className="truncate">{dt.feeder_name}</span>
                          </div>
                        </div>
                      </div>
                      <span className="font-bold text-slate-800 shrink-0 ml-2">
                        {dt.loss_pct.toFixed(1)}%
                      </span>
                    </div>
                    <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${barColor}`}
                        style={{ width: `${Math.min(100, dt.loss_pct)}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Quick Actions */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-800">Quick Actions</h2>
          <div className="space-y-3">
            <button
              onClick={() => router.push("/theft")}
              className="w-full flex items-center gap-4 px-4 py-3.5 rounded-lg border border-slate-200 hover:border-red-300 hover:bg-red-50 transition-colors group"
            >
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-red-100 group-hover:bg-red-200 shrink-0">
                <Shield size={18} className="text-red-600" />
              </div>
              <div className="text-left flex-1">
                <p className="text-sm font-semibold text-slate-800 group-hover:text-red-700">
                  Run Theft Scan
                </p>
                <p className="text-xs text-slate-500">
                  Detect suspicious meters using ML + statistical analysis
                </p>
              </div>
              {hasTheftAlerts && (
                <span className="text-xs font-bold text-white bg-red-500 px-2 py-0.5 rounded-full shrink-0">
                  {theftStats!.new} new
                </span>
              )}
            </button>
            <button
              onClick={() => router.push("/inspection")}
              className="w-full flex items-center gap-4 px-4 py-3.5 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50 transition-colors group"
            >
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-indigo-100 group-hover:bg-indigo-200 shrink-0">
                <ClipboardList size={18} className="text-indigo-600" />
              </div>
              <div className="text-left flex-1">
                <p className="text-sm font-semibold text-slate-800 group-hover:text-indigo-700">
                  View Inspection Queue
                </p>
                <p className="text-xs text-slate-500">
                  Prioritized field inspection list for your team
                </p>
              </div>
              <RefreshCw size={14} className="text-slate-300 shrink-0" />
            </button>
            <button
              onClick={() => router.push("/losses")}
              className="w-full flex items-center gap-4 px-4 py-3.5 rounded-lg border border-slate-200 hover:border-amber-300 hover:bg-amber-50 transition-colors group"
            >
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-amber-100 group-hover:bg-amber-200 shrink-0">
                <TrendingDown size={18} className="text-amber-600" />
              </div>
              <div className="text-left flex-1">
                <p className="text-sm font-semibold text-slate-800 group-hover:text-amber-700">
                  Loss Localization
                </p>
                <p className="text-xs text-slate-500">
                  Identify worst-performing feeders and distribution transformers
                </p>
              </div>
            </button>
          </div>
        </div>
      </div>

      {/* Loss Trend Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-semibold text-slate-800 mb-4">
          Loss Trend (Daily, FY 2024)
        </h2>
        {trend.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-slate-400 text-sm">
            No trend data available
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={trend} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="lossGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis
                dataKey="date"
                tickFormatter={(v) =>
                  new Date(v).toLocaleDateString("en-IN", {
                    month: "short",
                    day: "numeric",
                  })
                }
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v) => `${v}%`}
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                formatter={(v: unknown) => [`${Number(v).toFixed(2)}%`, "Loss %"]}
                labelFormatter={(l: unknown) =>
                  new Date(String(l)).toLocaleDateString("en-IN", {
                    year: "numeric",
                    month: "long",
                    day: "numeric",
                  })
                }
                contentStyle={{
                  borderRadius: "8px",
                  border: "1px solid #e2e8f0",
                  fontSize: 12,
                }}
              />
              <Area
                type="monotone"
                dataKey="loss_pct"
                stroke="#6366f1"
                strokeWidth={2}
                fill="url(#lossGradient)"
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Recent Quality Issues */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">
          Recent Quality Issues
        </h2>
        <DataTable
          columns={issueColumns}
          data={issues.slice(0, 10)}
          emptyMessage="No quality issues reported."
        />
      </div>
    </div>
  );
}
