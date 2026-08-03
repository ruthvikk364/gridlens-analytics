"use client";

import { Fragment, useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { Cpu, ChevronDown, ChevronRight, AlertTriangle } from "lucide-react";

interface DTHealth {
  dt_name: string;
  dt_id?: string;
  health_score: number;
  risk_level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  loading_pct: number;
  avg_voltage: number;
  avg_power_factor: number;
  issues: string[];
  recommendation: string;
}

function healthBarColor(score: number): string {
  if (score < 40) return "bg-red-500";
  if (score < 60) return "bg-amber-500";
  if (score < 80) return "bg-yellow-400";
  return "bg-green-500";
}

function riskBadge(risk: string) {
  const map: Record<string, string> = {
    CRITICAL: "bg-red-100 text-red-700 border border-red-300",
    HIGH: "bg-orange-100 text-orange-700 border border-orange-300",
    MEDIUM: "bg-amber-100 text-amber-700 border border-amber-300",
    LOW: "bg-green-100 text-green-700 border border-green-300",
  };
  return map[risk] ?? "bg-slate-100 text-slate-600";
}

function rowBg(risk: string): string {
  if (risk === "CRITICAL") return "bg-red-50";
  if (risk === "HIGH") return "bg-orange-50";
  return "";
}

export default function TransformerHealthPage() {
  const [dts, setDts] = useState<DTHealth[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  useEffect(() => {
    fetchAPI("/transformer-health/analysis")
      .then((data) => {
        const list: DTHealth[] = Array.isArray(data) ? data : data?.transformers ?? data?.data ?? [];
        list.sort((a, b) => a.health_score - b.health_score);
        setDts(list);
      })
      .catch(() => setError("Failed to load transformer health data."))
      .finally(() => setLoading(false));
  }, []);

  const atRisk = dts.filter((d) => d.risk_level === "HIGH" || d.risk_level === "CRITICAL").length;
  const avgScore =
    dts.length > 0 ? dts.reduce((s, d) => s + d.health_score, 0) / dts.length : 0;

  function toggleRow(name: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading transformer health data...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-indigo-100">
          <Cpu size={22} className="text-indigo-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Transformer Health Monitor</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time health scoring and risk assessment for all distribution transformers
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
          title="Total DTs"
          value={dts.length}
          subtitle="Distribution transformers monitored"
          color="indigo"
          icon={<Cpu size={20} />}
        />
        <KPICard
          title="At Risk"
          value={atRisk}
          subtitle="HIGH or CRITICAL risk level"
          color={atRisk > 0 ? "red" : "green"}
          icon={<AlertTriangle size={20} />}
        />
        <KPICard
          title="Avg Health Score"
          value={dts.length > 0 ? `${avgScore.toFixed(1)}/100` : "—"}
          subtitle="Across all transformers"
          color={avgScore < 50 ? "red" : avgScore < 70 ? "amber" : "green"}
        />
      </div>

      {/* Table */}
      {dts.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-400 text-sm">
          No transformer health data available.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="w-8 px-3 py-3" />
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">DT Name</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Health Score</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Risk</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Loading %</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Voltage (V)</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Power Factor</th>
                </tr>
              </thead>
              <tbody>
                {dts.map((dt) => {
                  const key = dt.dt_id ?? dt.dt_name;
                  const isOpen = expanded.has(key);
                  const bg = rowBg(dt.risk_level);
                  return (
                    <Fragment key={key}>
                      <tr
                        className={`border-b border-slate-100 hover:brightness-95 cursor-pointer transition-colors ${bg}`}
                        onClick={() => toggleRow(key)}
                      >
                        <td className="px-3 py-3 text-slate-400">
                          {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                        </td>
                        <td className="px-4 py-3 font-medium text-slate-800">{dt.dt_name}</td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-3">
                            <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden min-w-[80px]">
                              <div
                                className={`h-full rounded-full ${healthBarColor(dt.health_score)}`}
                                style={{ width: `${dt.health_score}%` }}
                              />
                            </div>
                            <span className="text-xs font-semibold text-slate-700 w-10 text-right">
                              {dt.health_score.toFixed(0)}
                            </span>
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${riskBadge(dt.risk_level)}`}>
                            {dt.risk_level}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-slate-700">{dt.loading_pct.toFixed(1)}%</td>
                        <td className="px-4 py-3 text-slate-700">{dt.avg_voltage.toFixed(1)}</td>
                        <td className="px-4 py-3 text-slate-700">{dt.avg_power_factor.toFixed(3)}</td>
                      </tr>
                      {isOpen && (
                        <tr key={`${key}-detail`} className={`border-b border-slate-200 ${bg}`}>
                          <td colSpan={7} className="px-6 py-4">
                            <div className="space-y-3">
                              {dt.issues.length > 0 && (
                                <div>
                                  <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">
                                    Issues Detected
                                  </p>
                                  <ul className="space-y-1">
                                    {dt.issues.map((issue, i) => (
                                      <li key={i} className="flex items-start gap-2 text-sm text-slate-700">
                                        <span className="mt-1 w-1.5 h-1.5 rounded-full bg-red-400 shrink-0" />
                                        {issue}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              <div>
                                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1">
                                  Recommendation
                                </p>
                                <p className="text-sm text-slate-700 bg-indigo-50 border border-indigo-100 rounded-lg px-3 py-2">
                                  {dt.recommendation}
                                </p>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
