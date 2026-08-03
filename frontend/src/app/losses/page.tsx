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
import { TrendingDown, Zap, Activity, ChevronDown, ChevronRight } from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────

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

interface DTRow {
  dt_id: string;
  dt_name: string;
  lat?: number;
  lng?: number;
  loss_kwh: number;
  loss_pct: number;
  contribution_pct: number;
}

interface FeederRow {
  feeder_id: string;
  feeder_name: string;
  circle?: string;
  energy_input_kwh: number;
  loss_kwh: number;
  loss_pct: number;
  dts: DTRow[];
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

// ─── Helpers ──────────────────────────────────────────────────────────────────

function lossPctColor(pct: number) {
  if (pct < 10) return { bar: "#22c55e", bg: "bg-green-500", badge: "bg-green-100 text-green-800" };
  if (pct < 20) return { bar: "#f59e0b", bg: "bg-amber-500", badge: "bg-amber-100 text-amber-800" };
  return { bar: "#ef4444", bg: "bg-red-500", badge: "bg-red-100 text-red-800" };
}

// ─── Loss Bar ─────────────────────────────────────────────────────────────────

function LossBar({ pct, maxPct = 100 }: { pct: number; maxPct?: number }) {
  const c = lossPctColor(pct);
  const width = Math.min(100, (pct / maxPct) * 100);
  return (
    <div className="flex items-center gap-2 min-w-0">
      <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden min-w-[80px]">
        <div
          className={`h-full rounded-full transition-all duration-500 ${c.bg}`}
          style={{ width: `${width}%` }}
        />
      </div>
      <span className={`text-xs font-bold px-2 py-0.5 rounded-full shrink-0 ${c.badge}`}>
        {pct.toFixed(1)}%
      </span>
    </div>
  );
}

// ─── Feeder Row ───────────────────────────────────────────────────────────────

function FeederRow({ feeder, maxPct }: { feeder: FeederRow; maxPct: number }) {
  const [expanded, setExpanded] = useState(true);
  const sortedDTs = [...feeder.dts].sort((a, b) => b.loss_pct - a.loss_pct);

  return (
    <>
      <tr
        className="border-b border-slate-200 bg-slate-50 hover:bg-slate-100 cursor-pointer transition-colors"
        onClick={() => setExpanded((e) => !e)}
      >
        <td className="px-4 py-3">
          <div className="flex items-center gap-2">
            {expanded ? (
              <ChevronDown size={14} className="text-slate-500 shrink-0" />
            ) : (
              <ChevronRight size={14} className="text-slate-500 shrink-0" />
            )}
            <div>
              <p className="font-semibold text-slate-800 text-sm">{feeder.feeder_name}</p>
              {feeder.circle && (
                <p className="text-xs text-slate-400">{feeder.circle}</p>
              )}
            </div>
          </div>
        </td>
        <td className="px-4 py-3 min-w-[200px]">
          <LossBar pct={feeder.loss_pct} maxPct={maxPct} />
        </td>
        <td className="px-4 py-3 text-sm font-semibold text-slate-700 text-right">
          {feeder.loss_kwh.toLocaleString("en-IN")} kWh
        </td>
        <td className="px-4 py-3 text-xs text-slate-400 text-right">
          {feeder.dts.length} DT{feeder.dts.length !== 1 ? "s" : ""}
        </td>
      </tr>
      {expanded &&
        sortedDTs.map((dt, idx) => {
          const c = lossPctColor(dt.loss_pct);
          const isWorst = idx === 0;
          return (
            <tr
              key={dt.dt_id}
              className={`border-b border-slate-100 transition-colors ${
                isWorst ? "bg-red-50 hover:bg-red-100" : "bg-white hover:bg-slate-50"
              }`}
            >
              <td className="px-4 py-2.5 pl-10">
                <div className="flex items-center gap-2">
                  <span className="text-slate-300 text-xs">├─</span>
                  <div>
                    <p className="text-sm font-medium text-slate-700">
                      {dt.dt_name}
                      {isWorst && (
                        <span className="ml-2 text-xs font-bold text-red-600 bg-red-100 px-1.5 py-0.5 rounded">
                          WORST
                        </span>
                      )}
                    </p>
                    <p className="text-xs text-slate-400 font-mono">{dt.dt_id}</p>
                  </div>
                </div>
              </td>
              <td className="px-4 py-2.5 min-w-[200px]">
                <LossBar pct={dt.loss_pct} maxPct={maxPct} />
              </td>
              <td className="px-4 py-2.5 text-sm text-slate-600 text-right">
                {dt.loss_kwh.toLocaleString("en-IN")} kWh
              </td>
              <td className="px-4 py-2.5 text-right">
                <span className={`text-xs px-2 py-0.5 rounded-full ${c.badge}`}>
                  {dt.contribution_pct.toFixed(1)}% of feeder
                </span>
              </td>
            </tr>
          );
        })}
    </>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function LossesPage() {
  const [summary, setSummary] = useState<LossSummary | null>(null);
  const [trend, setTrend] = useState<TrendPoint[]>([]);
  const [feeders, setFeeders] = useState<FeederRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [localizeLoading, setLocalizeLoading] = useState(true);
  const [interval, setInterval] = useState<Interval>("daily");
  const [dateRange, setDateRange] = useState<DateRangeKey>("2024");

  const { start, end } = DATE_RANGES[dateRange];

  useEffect(() => {
    setLoading(true);
    Promise.allSettled([
      fetchAPI("/losses/summary", { start, end }),
      fetchAPI("/losses/trend", { start, end, interval }),
    ])
      .then(([sRes, tRes]) => {
        if (sRes.status === "fulfilled") setSummary(sRes.value);
        if (tRes.status === "fulfilled")
          setTrend(Array.isArray(tRes.value) ? tRes.value : tRes.value?.data ?? []);
      })
      .finally(() => setLoading(false));
  }, [start, end, interval]);

  useEffect(() => {
    setLocalizeLoading(true);
    fetchAPI("/losses/localize", { start, end })
      .then((data) => {
        const rows = Array.isArray(data) ? data : data?.feeders ?? [];
        setFeeders(rows);
      })
      .catch(() => setFeeders([]))
      .finally(() => setLocalizeLoading(false));
  }, [start, end]);

  // Max loss pct across all feeders + DTs for scaling bars
  const maxPct = Math.max(
    ...feeders.map((f) => f.loss_pct),
    ...feeders.flatMap((f) => f.dts.map((d) => d.loss_pct)),
    1
  );

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Loss Intelligence</h1>
          <p className="text-sm text-slate-500 mt-1">
            AT&amp;C loss tracking and feeder-level localization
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

      {/* Loss Localization */}
      <div className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-slate-800">Loss Localization</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Feeder → DT hierarchy sorted by loss severity. Green &lt;10%, Amber 10–20%, Red &gt;20%.
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50">
                <th className="px-4 py-3 text-left font-semibold text-slate-600">Feeder / DT</th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600 min-w-[220px]">
                  Loss %
                </th>
                <th className="px-4 py-3 text-right font-semibold text-slate-600">Loss (kWh)</th>
                <th className="px-4 py-3 text-right font-semibold text-slate-600">Contribution</th>
              </tr>
            </thead>
            <tbody>
              {localizeLoading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={i} className="border-b border-slate-100">
                    <td className="px-4 py-3" colSpan={4}>
                      <div className="h-4 bg-slate-100 rounded animate-pulse" />
                    </td>
                  </tr>
                ))
              ) : feeders.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-10 text-center text-slate-400">
                    No localization data available for this period.
                  </td>
                </tr>
              ) : (
                feeders
                  .sort((a, b) => b.loss_pct - a.loss_pct)
                  .map((feeder) => (
                    <FeederRow key={feeder.feeder_id} feeder={feeder} maxPct={maxPct} />
                  ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Trend Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
          <h2 className="text-base font-semibold text-slate-800">Loss Trend</h2>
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
    </div>
  );
}
