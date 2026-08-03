"use client";

import { useEffect, useState } from "react";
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
import { Gauge, ShieldCheck, TrendingDown, AlertTriangle } from "lucide-react";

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

export default function DashboardPage() {
  const [quality, setQuality] = useState<QualityOverview | null>(null);
  const [losses, setLosses] = useState<LossSummary | null>(null);
  const [trend, setTrend] = useState<LossTrendPoint[]>([]);
  const [issues, setIssues] = useState<QualityIssue[]>([]);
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
    ])
      .then(([qRes, lRes, tRes, iRes]) => {
        if (qRes.status === "fulfilled") setQuality(qRes.value);
        if (lRes.status === "fulfilled") setLosses(lRes.value);
        if (tRes.status === "fulfilled")
          setTrend(Array.isArray(tRes.value) ? tRes.value : tRes.value?.data ?? []);
        if (iRes.status === "fulfilled")
          setIssues(Array.isArray(iRes.value) ? iRes.value : iRes.value?.issues ?? []);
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
                dataKey="timestamp"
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
