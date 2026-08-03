"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { TrendingDown, Zap, Activity } from "lucide-react";

interface LossSummary {
  energy_input_kwh: number;
  energy_consumed_kwh: number;
  loss_kwh: number;
  atc_loss_pct: number;
}

interface TrendPoint {
  timestamp: string;
  loss_pct: number;
  loss_kwh?: number;
  [key: string]: unknown;
}

interface HeatmapRow {
  transformer_id: string;
  name?: string;
  lat?: number;
  lng?: number;
  loss_pct: number;
  [key: string]: unknown;
}

type Interval = "daily" | "weekly" | "monthly";

const DATE_RANGES = {
  "2024": { start: "2024-01-01T00:00:00Z", end: "2024-12-31T23:59:59Z" },
  "Q1-2024": { start: "2024-01-01T00:00:00Z", end: "2024-03-31T23:59:59Z" },
  "Q2-2024": { start: "2024-04-01T00:00:00Z", end: "2024-06-30T23:59:59Z" },
  "Q3-2024": { start: "2024-07-01T00:00:00Z", end: "2024-09-30T23:59:59Z" },
  "Q4-2024": { start: "2024-10-01T00:00:00Z", end: "2024-12-31T23:59:59Z" },
};

type DateRangeKey = keyof typeof DATE_RANGES;

function lossColor(pct: number) {
  if (pct < 10) return "bg-green-100 text-green-800";
  if (pct < 20) return "bg-amber-100 text-amber-800";
  return "bg-red-100 text-red-800";
}

export default function LossesPage() {
  const [summary, setSummary] = useState<LossSummary | null>(null);
  const [trend, setTrend] = useState<TrendPoint[]>([]);
  const [heatmap, setHeatmap] = useState<HeatmapRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [interval, setInterval] = useState<Interval>("daily");
  const [dateRange, setDateRange] = useState<DateRangeKey>("2024");

  const { start, end } = DATE_RANGES[dateRange];

  useEffect(() => {
    setLoading(true);
    Promise.allSettled([
      fetchAPI("/losses/summary", { start, end }),
      fetchAPI("/losses/trend", { start, end, interval }),
      fetchAPI("/losses/heatmap", { start, end }),
    ])
      .then(([sRes, tRes, hRes]) => {
        if (sRes.status === "fulfilled") setSummary(sRes.value);
        if (tRes.status === "fulfilled")
          setTrend(Array.isArray(tRes.value) ? tRes.value : tRes.value?.data ?? []);
        if (hRes.status === "fulfilled")
          setHeatmap(
            Array.isArray(hRes.value) ? hRes.value : hRes.value?.data ?? []
          );
      })
      .finally(() => setLoading(false));
  }, [start, end, interval]);

  const sortedHeatmap = [...heatmap].sort((a, b) => b.loss_pct - a.loss_pct);

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Loss Analytics</h1>
          <p className="text-sm text-slate-500 mt-1">
            AT&C loss tracking across your distribution network
          </p>
        </div>
        <div className="flex gap-2">
          <select
            value={dateRange}
            onChange={(e) => setDateRange(e.target.value as DateRangeKey)}
            className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {Object.keys(DATE_RANGES).map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="AT&C Loss %"
          value={
            summary?.atc_loss_pct != null
              ? `${summary.atc_loss_pct.toFixed(2)}%`
              : "—"
          }
          subtitle="Aggregate loss percentage"
          color={
            summary?.atc_loss_pct != null
              ? summary.atc_loss_pct > 20
                ? "red"
                : summary.atc_loss_pct > 10
                ? "amber"
                : "green"
              : "slate"
          }
          icon={<TrendingDown size={20} />}
        />
        <KPICard
          title="Energy Input"
          value={
            summary?.energy_input_kwh != null
              ? `${(summary.energy_input_kwh / 1000).toFixed(1)} MWh`
              : "—"
          }
          subtitle="Total energy injected"
          color="indigo"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="Energy Consumed"
          value={
            summary?.energy_consumed_kwh != null
              ? `${(summary.energy_consumed_kwh / 1000).toFixed(1)} MWh`
              : "—"
          }
          subtitle="Total energy billed"
          color="green"
          icon={<Activity size={20} />}
        />
        <KPICard
          title="Loss (kWh)"
          value={
            summary?.loss_kwh != null
              ? `${summary.loss_kwh.toLocaleString("en-IN")} kWh`
              : "—"
          }
          subtitle="Absolute energy lost"
          color={
            summary?.atc_loss_pct != null && summary.atc_loss_pct > 20
              ? "red"
              : "amber"
          }
          icon={<TrendingDown size={20} />}
        />
      </div>

      {/* Trend Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
          <h2 className="text-base font-semibold text-slate-800">
            Loss Trend
          </h2>
          <div className="flex gap-1 rounded-lg border border-slate-200 p-0.5 bg-slate-50">
            {(["daily", "weekly", "monthly"] as Interval[]).map((iv) => (
              <button
                key={iv}
                onClick={() => setInterval(iv)}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${
                  interval === iv
                    ? "bg-white text-indigo-700 shadow-sm border border-slate-200"
                    : "text-slate-500 hover:text-slate-700"
                }`}
              >
                {iv.charAt(0).toUpperCase() + iv.slice(1)}
              </button>
            ))}
          </div>
        </div>
        {loading ? (
          <div className="h-48 flex items-center justify-center text-slate-400 text-sm">
            Loading…
          </div>
        ) : trend.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-slate-400 text-sm">
            No trend data available
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={trend} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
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
              <Legend />
              <Line
                type="monotone"
                dataKey="loss_pct"
                name="Loss %"
                stroke="#6366f1"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* DT Heatmap Table */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">
          Distribution Transformer Loss Heatmap
        </h2>
        <p className="text-xs text-slate-400">
          Ranked by loss percentage — Green &lt;10%, Amber 10–20%, Red &gt;20%
        </p>
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50">
                <th className="px-4 py-3 text-left font-semibold text-slate-600">
                  Rank
                </th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600">
                  DT / Transformer
                </th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600">
                  Location
                </th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600">
                  Loss %
                </th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-slate-400">
                    Loading…
                  </td>
                </tr>
              ) : sortedHeatmap.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-slate-400">
                    No heatmap data available.
                  </td>
                </tr>
              ) : (
                sortedHeatmap.map((row, i) => (
                  <tr
                    key={row.transformer_id}
                    className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                  >
                    <td className="px-4 py-3 text-slate-400 font-mono text-xs">
                      #{i + 1}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-800">
                        {row.name || row.transformer_id}
                      </p>
                      <p className="text-xs text-slate-400">
                        {row.transformer_id}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-slate-500 text-xs">
                      {row.lat != null && row.lng != null
                        ? `${row.lat.toFixed(4)}°N, ${row.lng.toFixed(4)}°E`
                        : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center px-2.5 py-1 rounded-lg text-sm font-bold ${lossColor(
                          row.loss_pct
                        )}`}
                      >
                        {row.loss_pct.toFixed(2)}%
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
