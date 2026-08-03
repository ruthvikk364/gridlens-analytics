"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { TrendingUp, Zap, Calendar } from "lucide-react";
import {
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";

interface HistoricalPoint {
  date: string;
  demand_kwh: number;
}

interface ForecastPoint {
  date: string;
  demand_kwh: number;
  lower_bound?: number;
  upper_bound?: number;
}

interface ForecastData {
  historical: HistoricalPoint[];
  forecast: ForecastPoint[];
  peak_forecast?: number;
  avg_daily_demand?: number;
  trend?: string;
}

type Horizon = 7 | 14 | 30;

const HORIZON_OPTIONS: Horizon[] = [7, 14, 30];

function trendColor(trend?: string): "green" | "red" | "amber" | "slate" {
  if (!trend) return "slate";
  const t = trend.toLowerCase();
  if (t.includes("up") || t.includes("increas") || t.includes("grow")) return "red";
  if (t.includes("down") || t.includes("decreas") || t.includes("fall")) return "green";
  return "amber";
}

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("en-IN", { month: "short", day: "numeric" });
}

export default function ForecastPage() {
  const [data, setData] = useState<ForecastData | null>(null);
  const [horizon, setHorizon] = useState<Horizon>(7);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchAPI("/forecast/demand", { horizon_days: String(horizon) })
      .then((d) => setData(d))
      .catch(() => setError("Failed to load demand forecast."))
      .finally(() => setLoading(false));
  }, [horizon]);

  // Merge historical + forecast for chart, flagging which is which
  type ChartPoint = {
    date: string;
    historical?: number;
    forecast?: number;
    lower_bound?: number;
    upper_bound?: number;
  };

  const chartData: ChartPoint[] = [
    ...(data?.historical ?? []).map((p) => ({
      date: p.date,
      historical: p.demand_kwh,
    })),
    ...(data?.forecast ?? []).map((p) => ({
      date: p.date,
      forecast: p.demand_kwh,
      lower_bound: p.lower_bound,
      upper_bound: p.upper_bound,
    })),
  ];

  const avgDemand = data?.avg_daily_demand ?? null;
  const peakForecast = data?.peak_forecast ?? null;

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-indigo-100">
            <TrendingUp size={22} className="text-indigo-600" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Demand Forecast</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              AI-powered short-term demand prediction with confidence intervals
            </p>
          </div>
        </div>

        {/* Horizon Selector */}
        <div className="flex items-center gap-2 bg-white border border-slate-200 rounded-lg p-1">
          {HORIZON_OPTIONS.map((h) => (
            <button
              key={h}
              onClick={() => setHorizon(h)}
              className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                horizon === h
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {h}d
            </button>
          ))}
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
          title="Avg Daily Demand"
          value={avgDemand != null ? `${avgDemand.toFixed(0)} kWh` : "—"}
          subtitle="Historical baseline average"
          color="indigo"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="Peak Forecast"
          value={peakForecast != null ? `${typeof peakForecast === "object" ? peakForecast.avg_demand_kwh?.toFixed(0) : String(peakForecast)} kWh` : "—"}
          subtitle={`Over next ${horizon} days`}
          color="amber"
          icon={<TrendingUp size={20} />}
        />
        <KPICard
          title="Trend"
          value={data?.trend ?? "—"}
          subtitle="Demand direction forecast"
          color={trendColor(data?.trend)}
          icon={<Calendar size={20} />}
        />
      </div>

      {/* Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-semibold text-slate-800 mb-4">
          Historical + {horizon}-Day Forecast
        </h2>
        {loading ? (
          <div className="h-64 flex items-center justify-center text-slate-400 text-sm">
            Loading forecast...
          </div>
        ) : chartData.length === 0 ? (
          <div className="h-64 flex items-center justify-center text-slate-400 text-sm">
            No forecast data available.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={320}>
            <ComposedChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="confGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.18} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0.04} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis
                dataKey="date"
                tickFormatter={formatDate}
                tick={{ fontSize: 10, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                tick={{ fontSize: 11, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
                tickFormatter={(v) => `${v}`}
                unit=" kWh"
              />
              <Tooltip
                labelFormatter={(l) =>
                  new Date(String(l)).toLocaleDateString("en-IN", {
                    year: "numeric",
                    month: "long",
                    day: "numeric",
                  })
                }
                formatter={(v: unknown, name: unknown) => [
                  `${Number(v).toFixed(0)} kWh`,
                  name === "historical"
                    ? "Historical"
                    : name === "forecast"
                    ? "Forecast"
                    : name === "upper_bound"
                    ? "Upper Bound"
                    : "Lower Bound",
                ]}
                contentStyle={{ borderRadius: "8px", border: "1px solid #e2e8f0", fontSize: 12 }}
              />
              <Legend
                formatter={(value) =>
                  value === "historical"
                    ? "Historical"
                    : value === "forecast"
                    ? "Forecast"
                    : value === "upper_bound"
                    ? "Upper Bound"
                    : "Lower Bound"
                }
              />
              {/* Confidence interval as filled area */}
              <Area
                type="monotone"
                dataKey="upper_bound"
                stroke="transparent"
                fill="url(#confGradient)"
                strokeWidth={0}
                name="upper_bound"
              />
              <Area
                type="monotone"
                dataKey="lower_bound"
                stroke="transparent"
                fill="#ffffff"
                strokeWidth={0}
                name="lower_bound"
              />
              {/* Historical line — solid */}
              <Line
                type="monotone"
                dataKey="historical"
                stroke="#6366f1"
                strokeWidth={2}
                dot={false}
                name="historical"
                connectNulls={false}
              />
              {/* Forecast line — dashed */}
              <Line
                type="monotone"
                dataKey="forecast"
                stroke="#f59e0b"
                strokeWidth={2}
                strokeDasharray="6 3"
                dot={false}
                name="forecast"
                connectNulls={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Forecast Table */}
      {data?.forecast && data.forecast.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="text-base font-semibold text-slate-800">Forecast Details</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Date</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Forecast (kWh)</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Lower Bound</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Upper Bound</th>
                </tr>
              </thead>
              <tbody>
                {data.forecast.map((p, i) => (
                  <tr key={i} className="border-b border-slate-100 hover:bg-slate-50 transition-colors">
                    <td className="px-4 py-3 text-slate-700">
                      {new Date(p.date).toLocaleDateString("en-IN", {
                        weekday: "short",
                        month: "short",
                        day: "numeric",
                      })}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-800">
                      {p.demand_kwh.toFixed(0)}
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {p.lower_bound != null ? p.lower_bound.toFixed(0) : "—"}
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {p.upper_bound != null ? p.upper_bound.toFixed(0) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
