"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import { ClipboardList, MapPin, AlertTriangle, ChevronRight } from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────

interface QueueItem {
  rank: number;
  flag_id: string;
  meter_serial: string;
  anomaly_type: string;
  confidence_score: number;
  estimated_loss_inr: number;
  location?: { lat: number; lng: number };
  detection_method: string;
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function confidenceBadge(score: number) {
  if (score >= 80) return "bg-red-100 text-red-700 border border-red-200";
  if (score >= 60) return "bg-amber-100 text-amber-700 border border-amber-200";
  return "bg-yellow-50 text-yellow-700 border border-yellow-200";
}

function anomalyBadge(type: string) {
  const map: Record<string, string> = {
    SUDDEN_DROP: "bg-red-100 text-red-700",
    PEER_OUTLIER: "bg-amber-100 text-amber-700",
    NIGHT_CONSUMPTION: "bg-purple-100 text-purple-700",
    METER_BYPASS: "bg-rose-100 text-rose-700",
    BILLING_MISMATCH: "bg-orange-100 text-orange-700",
  };
  return map[type] ?? "bg-slate-100 text-slate-700";
}

function methodBadge(method: string) {
  const map: Record<string, string> = {
    RULE: "bg-blue-100 text-blue-700",
    STATISTICAL: "bg-violet-100 text-violet-700",
    ML: "bg-teal-100 text-teal-700",
  };
  return map[method] ?? "bg-slate-100 text-slate-700";
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function InspectionPage() {
  const router = useRouter();
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAPI("/theft/queue")
      .then((data) => setQueue(Array.isArray(data) ? data : []))
      .catch(() => setQueue([]))
      .finally(() => setLoading(false));
  }, []);

  const totalLoss = queue.reduce((sum, item) => sum + item.estimated_loss_inr, 0);

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-start gap-4 flex-wrap">
        <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-indigo-600 shrink-0">
          <ClipboardList size={20} className="text-white" />
        </div>
        <div className="flex-1">
          <h1 className="text-2xl font-bold text-slate-900">Field Inspection Queue</h1>
          <p className="text-sm text-slate-500 mt-1">
            Prioritized list of meters for physical inspection, ranked by confidence and estimated loss
          </p>
        </div>
      </div>

      {/* Summary banner */}
      {!loading && queue.length > 0 && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-5 py-4 flex flex-wrap items-center gap-4">
          <AlertTriangle size={20} className="text-red-600 shrink-0" />
          <div className="flex-1">
            <p className="text-sm font-semibold text-red-800">
              {queue.length} inspection{queue.length !== 1 ? "s" : ""} pending
            </p>
            <p className="text-xs text-red-600 mt-0.5">
              ₹{totalLoss.toLocaleString("en-IN")} total estimated recovery potential
            </p>
          </div>
        </div>
      )}

      {/* Table */}
      <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50">
              <th className="px-4 py-3 text-left font-semibold text-slate-600 w-12">Rank</th>
              <th className="px-4 py-3 text-left font-semibold text-slate-600">Meter Serial</th>
              <th className="px-4 py-3 text-left font-semibold text-slate-600">Anomaly Type</th>
              <th className="px-4 py-3 text-left font-semibold text-slate-600">Method</th>
              <th className="px-4 py-3 text-left font-semibold text-slate-600">Confidence</th>
              <th className="px-4 py-3 text-right font-semibold text-slate-600">Est. Loss (₹)</th>
              <th className="px-4 py-3 text-left font-semibold text-slate-600">Location</th>
              <th className="px-4 py-3 text-right font-semibold text-slate-600"></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <tr key={i} className="border-b border-slate-100">
                  {Array.from({ length: 8 }).map((__, j) => (
                    <td key={j} className="px-4 py-3">
                      <div className="h-4 bg-slate-100 rounded animate-pulse" />
                    </td>
                  ))}
                </tr>
              ))
            ) : queue.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-12 text-center">
                  <ClipboardList size={36} className="text-slate-300 mx-auto mb-3" />
                  <p className="text-sm font-semibold text-slate-500">No inspections queued</p>
                  <p className="text-xs text-slate-400 mt-1">
                    Run a theft detection scan first to generate the inspection queue.
                  </p>
                  <button
                    onClick={() => router.push("/theft")}
                    className="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
                  >
                    Go to Theft Detection
                  </button>
                </td>
              </tr>
            ) : (
              queue.map((item) => (
                <tr
                  key={item.flag_id}
                  className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                >
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                      {item.rank}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-mono font-semibold text-slate-800">{item.meter_serial}</p>
                    <p className="text-xs text-slate-400 mt-0.5 font-mono">{item.flag_id}</p>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs px-2 py-0.5 rounded-full font-medium ${anomalyBadge(item.anomaly_type)}`}
                    >
                      {item.anomaly_type.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs px-2 py-0.5 rounded-full font-medium ${methodBadge(item.detection_method)}`}
                    >
                      {item.detection_method}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs px-2.5 py-1 rounded-full font-bold ${confidenceBadge(item.confidence_score)}`}
                    >
                      {item.confidence_score.toFixed(0)}%
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <span className="font-semibold text-slate-800">
                      ₹{item.estimated_loss_inr.toLocaleString("en-IN")}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {item.location ? (
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <MapPin size={12} className="shrink-0 text-slate-400" />
                        <span>
                          {item.location.lat.toFixed(4)}°N,{" "}
                          {item.location.lng.toFixed(4)}°E
                        </span>
                      </div>
                    ) : (
                      <span className="text-xs text-slate-300">—</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => router.push(`/theft?flag=${item.flag_id}`)}
                      className="inline-flex items-center gap-1 text-xs text-indigo-600 font-semibold hover:text-indigo-800 transition-colors"
                    >
                      View Details
                      <ChevronRight size={14} />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {!loading && queue.length > 0 && (
        <p className="text-xs text-slate-400 text-center">
          Showing {queue.length} meter{queue.length !== 1 ? "s" : ""} prioritized by confidence score × estimated loss
        </p>
      )}
    </div>
  );
}
