"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { Users, Clock, Zap } from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface Segment {
  name: string;
  count: number;
  avg_daily_kwh: number;
  peak_hour: number;
  meters?: string[];
  description?: string;
}

interface SegmentationSummary {
  total_consumers: number;
  avg_consumption: number;
  peak_demand_hour: number;
}

interface LoadProfilePoint {
  hour: number;
  avg_kwh: number;
  peak_kwh: number;
  min_kwh: number;
}

const SEGMENT_COLORS = [
  "bg-indigo-500",
  "bg-sky-500",
  "bg-emerald-500",
  "bg-amber-500",
  "bg-rose-500",
  "bg-violet-500",
  "bg-teal-500",
];

const CHART_COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#f43f5e"];

function formatHour(h: number): string {
  if (h === 0) return "12 AM";
  if (h === 12) return "12 PM";
  return h < 12 ? `${h} AM` : `${h - 12} PM`;
}

export default function SegmentationPage() {
  const [segments, setSegments] = useState<Segment[]>([]);
  const [summary, setSummary] = useState<SegmentationSummary | null>(null);
  const [loadProfile, setLoadProfile] = useState<LoadProfilePoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.allSettled([
      fetchAPI("/segmentation/consumers"),
      fetchAPI("/segmentation/load-profile"),
    ])
      .then(([segRes, profileRes]) => {
        if (segRes.status === "fulfilled") {
          const data = segRes.value;
          setSegments(Array.isArray(data) ? data : data?.segments ?? []);
          if (data?.summary) setSummary(data.summary);
        }
        if (profileRes.status === "fulfilled") {
          const data = profileRes.value;
          setLoadProfile(Array.isArray(data) ? data : data?.hours ?? []);
        }
      })
      .catch(() => setError("Failed to load segmentation data."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading consumer segmentation...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-sky-100">
          <Users size={22} className="text-sky-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Consumer Intelligence</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Behavioral segmentation and 24-hour load profiling across your consumer base
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KPICard
          title="Total Consumers"
          value={summary?.total_consumers ?? segments.reduce((s, g) => s + g.count, 0)}
          subtitle="Metered consumers across all feeders"
          color="indigo"
          icon={<Users size={20} />}
        />
        <KPICard
          title="Avg Daily Consumption"
          value={
            summary?.avg_consumption != null
              ? `${summary.avg_consumption.toFixed(1)} kWh`
              : segments.length > 0
              ? `${(segments.reduce((s, g) => s + g.avg_daily_kwh * g.count, 0) / segments.reduce((s, g) => s + g.count, 0)).toFixed(1)} kWh`
              : "—"
          }
          subtitle="Per consumer per day"
          color="indigo"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="Peak Demand Hour"
          value={
            summary?.peak_demand_hour != null
              ? formatHour(summary.peak_demand_hour)
              : loadProfile.length > 0
              ? formatHour(loadProfile.reduce((max, p) => (p.avg_kwh > max.avg_kwh ? p : max), loadProfile[0]).hour)
              : "—"
          }
          subtitle="Highest average grid load"
          color="amber"
          icon={<Clock size={20} />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* Segment Cards */}
        <div className="lg:col-span-2 space-y-3">
          <h2 className="text-base font-semibold text-slate-800">Consumer Segments</h2>
          {segments.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-400 text-sm">
              No segment data available.
            </div>
          ) : (
            segments.map((seg, i) => (
              <div
                key={seg.name}
                className="rounded-xl border border-slate-200 bg-white p-4 space-y-2"
              >
                <div className="flex items-center gap-3">
                  <span className={`w-3 h-3 rounded-full shrink-0 ${SEGMENT_COLORS[i % SEGMENT_COLORS.length]}`} />
                  <p className="font-semibold text-slate-800 text-sm">{seg.name}</p>
                  <span className="ml-auto text-xs font-bold text-slate-500">
                    {seg.count.toLocaleString("en-IN")} consumers
                  </span>
                </div>
                <div className="flex gap-4 text-xs text-slate-500 pl-6">
                  <span>
                    Avg: <strong className="text-slate-700">{seg.avg_daily_kwh.toFixed(1)} kWh/day</strong>
                  </span>
                  <span>
                    Peak: <strong className="text-slate-700">{formatHour(seg.peak_hour)}</strong>
                  </span>
                </div>
                {seg.description && (
                  <p className="text-xs text-slate-400 pl-6">{seg.description}</p>
                )}
              </div>
            ))
          )}
        </div>

        {/* Load Profile Chart */}
        <div className="lg:col-span-3 rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-base font-semibold text-slate-800 mb-4">24-Hour Load Profile</h2>
          {loadProfile.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-slate-400 text-sm">
              No load profile data available.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={loadProfile} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="rangeGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="avgGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0.05} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis
                  dataKey="hour"
                  tickFormatter={(v) => formatHour(Number(v))}
                  tick={{ fontSize: 10, fill: "#94a3b8" }}
                  axisLine={false}
                  tickLine={false}
                  interval={3}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: "#94a3b8" }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v) => `${v}`}
                  unit=" kWh"
                />
                <Tooltip
                  labelFormatter={(l) => `Hour: ${formatHour(Number(l))}`}
                  formatter={(v: unknown, name: unknown) => [
                    `${Number(v).toFixed(2)} kWh`,
                    name === "peak_kwh" ? "Peak" : name === "min_kwh" ? "Min" : "Avg",
                  ]}
                  contentStyle={{ borderRadius: "8px", border: "1px solid #e2e8f0", fontSize: 12 }}
                />
                <Area
                  type="monotone"
                  dataKey="peak_kwh"
                  stroke="transparent"
                  fill="url(#rangeGradient)"
                  strokeWidth={0}
                />
                <Area
                  type="monotone"
                  dataKey="avg_kwh"
                  stroke="#6366f1"
                  strokeWidth={2}
                  fill="url(#avgGradient)"
                />
                <Area
                  type="monotone"
                  dataKey="min_kwh"
                  stroke="#10b981"
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                  fill="transparent"
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
          <div className="flex items-center gap-6 mt-3 pl-2">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className="w-4 h-0.5 bg-indigo-500 inline-block" />
              Avg Load
            </div>
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className="w-4 h-0.5 bg-emerald-500 inline-block border-dashed border-t" style={{ borderTopStyle: "dashed" }} />
              Min Load
            </div>
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className="w-4 h-2 bg-indigo-100 inline-block rounded" />
              Peak Range
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
