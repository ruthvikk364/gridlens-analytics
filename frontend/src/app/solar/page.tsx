"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { Sun, TrendingDown, Zap } from "lucide-react";

interface SolarCandidate {
  meter_serial: string;
  dt_name?: string;
  daytime_pct: number;
  estimated_solar_kw: number;
  estimated_savings_pct: number;
  roi_years: number;
}

interface SolarAggregate {
  total_candidates: number;
  total_potential_solar_kw: number;
  avg_savings_pct?: number;
}

function roiColor(years: number): string {
  if (years < 3) return "bg-green-100 text-green-700";
  if (years <= 5) return "bg-amber-100 text-amber-700";
  return "bg-red-100 text-red-700";
}

export default function SolarPage() {
  const [candidates, setCandidates] = useState<SolarCandidate[]>([]);
  const [aggregate, setAggregate] = useState<SolarAggregate | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchAPI("/solar/potential")
      .then((data) => {
        const cands: SolarCandidate[] = Array.isArray(data)
          ? data
          : data?.solar_candidates ?? [];
        // Sort by ROI ascending (best first)
        cands.sort((a, b) => a.roi_years - b.roi_years);
        setCandidates(cands);
        if (data?.aggregate) setAggregate(data.aggregate);
      })
      .catch(() => setError("Failed to load solar potential data."))
      .finally(() => setLoading(false));
  }, []);

  const totalPotentialKw =
    aggregate?.total_potential_solar_kw ??
    candidates.reduce((s, c) => s + c.estimated_solar_kw, 0);
  const avgSavings =
    aggregate?.avg_savings_pct ??
    (candidates.length > 0
      ? candidates.reduce((s, c) => s + c.estimated_savings_pct, 0) / candidates.length
      : 0);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading solar potential analysis...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-yellow-100">
          <Sun size={22} className="text-yellow-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Solar & Net Metering Analysis</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Identify high-potential consumers for rooftop solar and net metering adoption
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
          title="Solar Candidates"
          value={aggregate?.total_candidates ?? candidates.length}
          subtitle="Meters with strong solar viability"
          color="amber"
          icon={<Sun size={20} />}
        />
        <KPICard
          title="Total Potential"
          value={`${totalPotentialKw.toFixed(1)} kW`}
          subtitle="Combined recommended solar capacity"
          color="green"
          icon={<Zap size={20} />}
        />
        <KPICard
          title="Avg Bill Savings"
          value={`${avgSavings.toFixed(1)}%`}
          subtitle="Estimated monthly savings per consumer"
          color="indigo"
          icon={<TrendingDown size={20} />}
        />
      </div>

      {/* ROI Legend */}
      <div className="flex items-center gap-4 text-xs">
        <span className="font-semibold text-slate-500 uppercase tracking-wide">ROI Legend:</span>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-green-100 text-green-700 font-medium">
          &lt; 3 years — Excellent
        </span>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-100 text-amber-700 font-medium">
          3–5 years — Good
        </span>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-red-100 text-red-700 font-medium">
          &gt; 5 years — Marginal
        </span>
      </div>

      {/* Candidates Table */}
      {candidates.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-400 text-sm">
          No solar candidates identified.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="text-base font-semibold text-slate-800">
              Solar Candidates — Ranked by ROI
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Rank</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Meter Serial</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">DT / Feeder</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Daytime Usage %</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Recommended kW</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">Savings %</th>
                  <th className="px-4 py-3 text-left font-semibold text-slate-600">ROI (years)</th>
                </tr>
              </thead>
              <tbody>
                {candidates.map((c, i) => (
                  <tr
                    key={c.meter_serial}
                    className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                  >
                    <td className="px-4 py-3 font-bold text-slate-400">#{i + 1}</td>
                    <td className="px-4 py-3 font-mono text-slate-800">{c.meter_serial}</td>
                    <td className="px-4 py-3 text-slate-600">{c.dt_name ?? "—"}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden max-w-[80px]">
                          <div
                            className="h-full rounded-full bg-yellow-400"
                            style={{ width: `${c.daytime_pct}%` }}
                          />
                        </div>
                        <span className="text-slate-700">{c.daytime_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-800">
                      {c.estimated_solar_kw.toFixed(2)} kW
                    </td>
                    <td className="px-4 py-3 text-slate-700">{c.estimated_savings_pct.toFixed(1)}%</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${roiColor(c.roi_years)}`}
                      >
                        {c.roi_years.toFixed(1)} yrs
                      </span>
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
