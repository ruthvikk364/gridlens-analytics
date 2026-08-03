"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { Car, Zap, AlertTriangle } from "lucide-react";

interface EVTransformer {
  dt_name: string;
  feeder_name?: string;
  rated_kva: number;
  current_load_kw?: number;
  spare_capacity_kw: number;
  ev_chargers_supportable_l1: number;
  ev_chargers_supportable_l2: number;
  is_critical?: boolean;
}

interface EVFeeder {
  feeder_id?: string;
  feeder_name: string;
  spare_capacity_kw?: number;
}

interface EVSummary {
  total_spare_capacity_kw: number;
  total_l1_chargers: number;
  total_l2_chargers: number;
  critical_dts: number;
}

function spareCapacityColor(spare: number, rated: number): string {
  const pct = rated > 0 ? (spare / (rated * 0.8)) * 100 : 50;
  if (pct < 20) return "text-red-600";
  if (pct < 50) return "text-amber-600";
  return "text-green-600";
}

function spareBarColor(spare: number, rated: number): string {
  const pct = rated > 0 ? (spare / (rated * 0.8)) * 100 : 50;
  if (pct < 20) return "bg-red-500";
  if (pct < 50) return "bg-amber-500";
  return "bg-green-500";
}

export default function EVPage() {
  const [transformers, setTransformers] = useState<EVTransformer[]>([]);
  const [feeders, setFeeders] = useState<EVFeeder[]>([]);
  const [summary, setSummary] = useState<EVSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchAPI("/ev/readiness")
      .then((data) => {
        setTransformers(Array.isArray(data) ? data : data?.transformers ?? []);
        setFeeders(data?.feeders ?? []);
        if (data?.summary) setSummary(data.summary);
      })
      .catch(() => setError("Failed to load EV readiness data."))
      .finally(() => setLoading(false));
  }, []);

  const totalSpare =
    summary?.total_spare_capacity_kw ??
    transformers.reduce((s, t) => s + t.spare_capacity_kw, 0);
  const totalL1 =
    summary?.total_l1_chargers ??
    transformers.reduce((s, t) => s + t.ev_chargers_supportable_l1, 0);
  const totalL2 =
    summary?.total_l2_chargers ??
    transformers.reduce((s, t) => s + t.ev_chargers_supportable_l2, 0);
  const criticalCount =
    summary?.critical_dts ??
    transformers.filter((t) => t.is_critical).length;

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading EV readiness data...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-emerald-100">
          <Car size={22} className="text-emerald-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">EV Readiness Assessment</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Distribution transformer capacity analysis for electric vehicle charging infrastructure
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Total Spare Capacity"
          value={`${totalSpare.toFixed(0)} kW`}
          subtitle="Available headroom across network"
          color="green"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="L1 Chargers (3.3 kW)"
          value={totalL1.toLocaleString("en-IN")}
          subtitle="Slow chargers supportable now"
          color="indigo"
          icon={<Car size={20} />}
        />
        <KPICard
          title="L2 Chargers (7 kW)"
          value={totalL2.toLocaleString("en-IN")}
          subtitle="Fast chargers supportable now"
          color="indigo"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="Critical DTs"
          value={criticalCount}
          subtitle="Transformers at capacity limit"
          color={criticalCount > 0 ? "red" : "green"}
          icon={<AlertTriangle size={20} />}
        />
      </div>

      {/* Transformer Table */}
      {transformers.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-400 text-sm">
          No transformer readiness data available.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="text-base font-semibold text-slate-800">
              DT-Level EV Readiness
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">DT Name</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Feeder</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Rated kVA</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Current Load</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Spare Capacity</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">L1 Chargers</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">L2 Chargers</th>
                </tr>
              </thead>
              <tbody>
                {transformers.map((t, i) => {
                  const isCritical = t.is_critical === true;
                  const barColor = spareBarColor(t.spare_capacity_kw, t.rated_kva);
                  const textColor = spareCapacityColor(t.spare_capacity_kw, t.rated_kva);
                  const spareBarWidth = Math.min(
                    100,
                    t.rated_kva > 0 ? (t.spare_capacity_kw / (t.rated_kva * 0.8)) * 100 : 50
                  );
                  return (
                    <tr
                      key={`${t.dt_name}-${i}`}
                      className={`border-b border-slate-100 transition-colors ${
                        isCritical ? "bg-red-50 hover:bg-red-100" : "hover:bg-slate-50"
                      }`}
                    >
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-slate-800">{t.dt_name}</span>
                          {isCritical && (
                            <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs font-semibold bg-red-100 text-red-700">
                              <AlertTriangle size={10} />
                              Critical
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{t.feeder_name ?? "—"}</td>
                      <td className="px-4 py-3 text-slate-700">{t.rated_kva.toFixed(0)} kVA</td>
                      <td className="px-4 py-3 text-slate-700">
                        {t.current_load_kw != null ? `${t.current_load_kw.toFixed(1)} kW` : "—"}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden max-w-[70px]">
                            <div
                              className={`h-full rounded-full ${barColor}`}
                              style={{ width: `${spareBarWidth}%` }}
                            />
                          </div>
                          <span className={`font-semibold ${textColor}`}>
                            {t.spare_capacity_kw.toFixed(1)} kW
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold">
                          {t.ev_chargers_supportable_l1}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-sky-50 text-sky-700 text-xs font-semibold">
                          {t.ev_chargers_supportable_l2}
                        </span>
                      </td>
                    </tr>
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
