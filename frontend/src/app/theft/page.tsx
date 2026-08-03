"use client";

import { useEffect, useState, useCallback } from "react";
import { fetchAPI, postAPI, patchAPI } from "@/lib/api";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import {
  Shield,
  AlertTriangle,
  RefreshCw,
  CheckCircle,
  XCircle,
  Eye,
  Zap,
  MapPin,
  Activity,
} from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Evidence {
  daily_consumption: number[];
  peer_avg?: number;
  meter_avg?: number;
  drop_pct?: number;
  dt_name?: string;
  feeder_name?: string;
  anomaly_score?: number;
}

interface TheftFlag {
  flag_id: string;
  meter_id: string;
  meter_serial: string;
  detection_method: "RULE" | "STATISTICAL" | "ML";
  anomaly_type: string;
  confidence_score: number;
  estimated_loss_kwh: number;
  estimated_loss_inr: number;
  status: "NEW" | "INVESTIGATING" | "CONFIRMED" | "FALSE_POSITIVE";
  detected_at: string;
  evidence: Evidence;
}

interface TheftStats {
  total_flags: number;
  new: number;
  confirmed: number;
  total_estimated_loss_kwh: number;
  total_estimated_loss_inr: number;
}

type StatusFilter = "ALL" | "NEW" | "INVESTIGATING" | "CONFIRMED" | "FALSE_POSITIVE";
type MethodFilter = "ALL" | "RULE" | "STATISTICAL" | "ML";

// ─── Helpers ──────────────────────────────────────────────────────────────────

function confidenceColor(score: number) {
  if (score >= 80) return { ring: "#dc2626", bg: "#fef2f2", text: "#991b1b", label: "HIGH" };
  if (score >= 60) return { ring: "#d97706", bg: "#fffbeb", text: "#92400e", label: "MEDIUM" };
  return { ring: "#ca8a04", bg: "#fefce8", text: "#713f12", label: "LOW" };
}

function confidenceCardBorder(score: number) {
  if (score >= 80) return "border-l-red-500";
  if (score >= 60) return "border-l-amber-500";
  return "border-l-yellow-400";
}

function anomalyBadgeColor(type: string) {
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

function detectionExplanation(flag: TheftFlag): string {
  const ev = flag.evidence;
  switch (flag.anomaly_type) {
    case "SUDDEN_DROP":
      return `This meter's daily consumption dropped by ${ev.drop_pct != null ? ev.drop_pct.toFixed(1) + "%" : "a significant amount"} compared to its historical average of ${ev.meter_avg != null ? ev.meter_avg.toFixed(1) + " kWh/day" : "its baseline"}. A sudden, sustained drop in consumption often indicates meter tampering or bypass.`;
    case "PEER_OUTLIER":
      return `This meter consumes significantly less than the ${ev.dt_name ?? "distribution transformer"} average of ${ev.peer_avg != null ? ev.peer_avg.toFixed(1) + " kWh/day" : "peers"}. Meters in the same DT with similar load profiles should have comparable consumption patterns.`;
    case "NIGHT_CONSUMPTION":
      return `Unusual consumption detected during off-peak nighttime hours when this meter's profile should be inactive. This pattern is consistent with illegal connections or meter tampering to mask actual consumption.`;
    case "METER_BYPASS":
      return `Statistical analysis indicates the meter readings do not match expected consumption for the connected load. The discrepancy (anomaly score: ${ev.anomaly_score != null ? ev.anomaly_score.toFixed(2) : "—"}) suggests the meter may be bypassed.`;
    case "BILLING_MISMATCH":
      return `Energy input to the transformer does not reconcile with billed units from connected meters including this one. The aggregate gap suggests unreported consumption.`;
    default:
      return `Anomaly detected via ${flag.detection_method} analysis with a confidence score of ${flag.confidence_score.toFixed(1)}. Investigation recommended.`;
  }
}

// ─── Confidence Gauge ─────────────────────────────────────────────────────────

function ConfidenceGauge({ score }: { score: number }) {
  const c = confidenceColor(score);
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const strokeDash = (score / 100) * circumference;

  return (
    <div className="flex flex-col items-center gap-2">
      <svg width="140" height="140" viewBox="0 0 140 140">
        <circle cx="70" cy="70" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="12" />
        <circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke={c.ring}
          strokeWidth="12"
          strokeDasharray={`${strokeDash} ${circumference}`}
          strokeLinecap="round"
          transform="rotate(-90 70 70)"
          style={{ transition: "stroke-dasharray 0.5s ease" }}
        />
        <text x="70" y="65" textAnchor="middle" fontSize="28" fontWeight="700" fill={c.ring}>
          {score.toFixed(0)}
        </text>
        <text x="70" y="83" textAnchor="middle" fontSize="11" fill="#94a3b8">
          / 100
        </text>
      </svg>
      <span
        className="text-xs font-bold px-3 py-1 rounded-full"
        style={{ background: c.bg, color: c.text }}
      >
        {c.label} CONFIDENCE
      </span>
    </div>
  );
}

// ─── Flag Card ────────────────────────────────────────────────────────────────

function FlagCard({
  flag,
  selected,
  onClick,
}: {
  flag: TheftFlag;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`w-full text-left border-l-4 rounded-lg border border-slate-200 bg-white p-4 transition-all hover:shadow-md ${confidenceCardBorder(flag.confidence_score)} ${
        selected ? "ring-2 ring-indigo-500 shadow-md" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <p className="font-semibold text-slate-800 text-sm font-mono">{flag.meter_serial}</p>
        <span className="text-xs font-bold text-slate-500">
          {flag.confidence_score.toFixed(0)}%
        </span>
      </div>
      <div className="flex flex-wrap gap-1.5 mb-2">
        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${anomalyBadgeColor(flag.anomaly_type)}`}>
          {flag.anomaly_type.replace(/_/g, " ")}
        </span>
        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${methodBadge(flag.detection_method)}`}>
          {flag.detection_method}
        </span>
      </div>
      <p className="text-xs text-slate-500">
        Est. loss:{" "}
        <span className="font-semibold text-slate-700">
          ₹{flag.estimated_loss_inr.toLocaleString("en-IN")}
        </span>
      </p>
    </button>
  );
}

// ─── Investigation Panel ──────────────────────────────────────────────────────

function InvestigationPanel({
  flag,
  onAction,
}: {
  flag: TheftFlag;
  onAction: () => void;
}) {
  const [acting, setActing] = useState(false);

  const handleAction = async (status: string) => {
    setActing(true);
    try {
      await patchAPI(`/theft/flags/${flag.flag_id}`, { status });
      onAction();
    } catch {
      // ignore
    } finally {
      setActing(false);
    }
  };

  const ev = flag.evidence;
  const days = ev.daily_consumption ?? [];

  // Build chart data
  const chartData = days.map((kwh, i) => ({
    day: `D${i + 1}`,
    consumption: kwh,
    peer_avg: ev.peer_avg ?? null,
  }));

  // Find drop point for SUDDEN_DROP (largest single-day drop)
  let dropIndex: number | null = null;
  if (flag.anomaly_type === "SUDDEN_DROP" && days.length > 1) {
    let maxDrop = 0;
    for (let i = 1; i < days.length; i++) {
      const drop = days[i - 1] - days[i];
      if (drop > maxDrop) {
        maxDrop = drop;
        dropIndex = i;
      }
    }
  }

  const c = confidenceColor(flag.confidence_score);

  return (
    <div className="h-full overflow-y-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 font-mono">{flag.meter_serial}</h2>
          <p className="text-sm text-slate-500 mt-0.5">Flag ID: {flag.flag_id}</p>
        </div>
        <span
          className={`text-xs font-bold px-3 py-1.5 rounded-full ${
            flag.status === "NEW"
              ? "bg-blue-100 text-blue-700"
              : flag.status === "CONFIRMED"
              ? "bg-red-100 text-red-700"
              : flag.status === "FALSE_POSITIVE"
              ? "bg-green-100 text-green-700"
              : "bg-amber-100 text-amber-700"
          }`}
        >
          {flag.status.replace(/_/g, " ")}
        </span>
      </div>

      {/* Meter info + confidence gauge */}
      <div className="grid grid-cols-2 gap-6">
        <div className="space-y-3">
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Meter Details
          </h3>
          <div className="space-y-2">
            {[
              { icon: <Zap size={14} />, label: "Meter ID", value: flag.meter_id },
              { icon: <MapPin size={14} />, label: "DT", value: ev.dt_name ?? "—" },
              { icon: <Activity size={14} />, label: "Feeder", value: ev.feeder_name ?? "—" },
              {
                icon: <AlertTriangle size={14} />,
                label: "Detection",
                value: flag.detection_method,
              },
              {
                icon: <Zap size={14} />,
                label: "Est. Loss kWh",
                value: `${flag.estimated_loss_kwh.toLocaleString("en-IN")} kWh`,
              },
              {
                icon: <Zap size={14} />,
                label: "Est. Loss ₹",
                value: `₹${flag.estimated_loss_inr.toLocaleString("en-IN")}`,
              },
              {
                icon: <Activity size={14} />,
                label: "Detected",
                value: new Date(flag.detected_at).toLocaleDateString("en-IN", {
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                }),
              },
            ].map(({ icon, label, value }) => (
              <div key={label} className="flex items-center gap-2">
                <span className="text-slate-400">{icon}</span>
                <span className="text-xs text-slate-500 w-24 shrink-0">{label}</span>
                <span className="text-sm font-medium text-slate-800 truncate">{value}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-col items-center justify-center">
          <ConfidenceGauge score={flag.confidence_score} />
        </div>
      </div>

      {/* Peer comparison bar */}
      {ev.peer_avg != null && ev.meter_avg != null && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Peer Comparison
          </h3>
          <div className="space-y-2">
            <div>
              <div className="flex justify-between text-xs text-slate-600 mb-1">
                <span>This meter avg</span>
                <span className="font-semibold">{ev.meter_avg.toFixed(1)} kWh/day</span>
              </div>
              <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${Math.min(100, (ev.meter_avg / Math.max(ev.peer_avg, ev.meter_avg)) * 100)}%`,
                    backgroundColor: c.ring,
                    transition: "width 0.5s ease",
                  }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-xs text-slate-600 mb-1">
                <span>DT peer average</span>
                <span className="font-semibold">{ev.peer_avg.toFixed(1)} kWh/day</span>
              </div>
              <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full bg-slate-400 rounded-full"
                  style={{
                    width: `${Math.min(100, (ev.peer_avg / Math.max(ev.peer_avg, ev.meter_avg)) * 100)}%`,
                    transition: "width 0.5s ease",
                  }}
                />
              </div>
            </div>
          </div>
          {ev.meter_avg < ev.peer_avg && (
            <p className="text-xs text-red-600 font-medium">
              This meter consumes {((1 - ev.meter_avg / ev.peer_avg) * 100).toFixed(1)}% less than DT peers
            </p>
          )}
        </div>
      )}

      {/* Evidence chart */}
      {chartData.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Daily Consumption (last {chartData.length} days)
          </h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis
                dataKey="day"
                tick={{ fontSize: 10, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
                interval={4}
              />
              <YAxis
                tickFormatter={(v) => `${v}`}
                tick={{ fontSize: 10, fill: "#94a3b8" }}
                axisLine={false}
                tickLine={false}
                unit=" kWh"
              />
              <Tooltip
                formatter={(v: unknown) => [`${Number(v).toFixed(2)} kWh`]}
                contentStyle={{ borderRadius: "8px", border: "1px solid #e2e8f0", fontSize: 12 }}
              />
              {/* Peer avg reference line for PEER_OUTLIER */}
              {flag.anomaly_type === "PEER_OUTLIER" && ev.peer_avg != null && (
                <ReferenceLine
                  y={ev.peer_avg}
                  stroke="#94a3b8"
                  strokeDasharray="4 4"
                  label={{ value: "Peer Avg", position: "insideTopRight", fontSize: 10, fill: "#94a3b8" }}
                />
              )}
              {/* Drop point marker for SUDDEN_DROP */}
              {flag.anomaly_type === "SUDDEN_DROP" && dropIndex != null && (
                <ReferenceLine
                  x={`D${dropIndex + 1}`}
                  stroke="#dc2626"
                  strokeDasharray="4 4"
                  label={{ value: "Drop", position: "top", fontSize: 10, fill: "#dc2626" }}
                />
              )}
              <Line
                type="monotone"
                dataKey="consumption"
                stroke={c.ring}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4 }}
                name="consumption"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Detection explanation */}
      <div className="rounded-xl border border-slate-200 p-4 space-y-2" style={{ background: c.bg }}>
        <h3 className="text-xs font-semibold uppercase tracking-wider" style={{ color: c.text }}>
          Why was this flagged?
        </h3>
        <p className="text-sm text-slate-700 leading-relaxed">{detectionExplanation(flag)}</p>
      </div>

      {/* Action buttons */}
      {flag.status !== "CONFIRMED" && flag.status !== "FALSE_POSITIVE" && (
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => handleAction("CONFIRMED")}
            disabled={acting}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-red-600 text-white text-sm font-semibold hover:bg-red-700 disabled:opacity-50 transition-colors"
          >
            <CheckCircle size={16} />
            Confirm Theft
          </button>
          <button
            onClick={() => handleAction("INVESTIGATING")}
            disabled={acting}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-amber-500 text-white text-sm font-semibold hover:bg-amber-600 disabled:opacity-50 transition-colors"
          >
            <Eye size={16} />
            Mark Investigating
          </button>
          <button
            onClick={() => handleAction("FALSE_POSITIVE")}
            disabled={acting}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-200 text-slate-700 text-sm font-semibold hover:bg-slate-300 disabled:opacity-50 transition-colors"
          >
            <XCircle size={16} />
            False Positive
          </button>
        </div>
      )}
      {(flag.status === "CONFIRMED" || flag.status === "FALSE_POSITIVE") && (
        <div className="rounded-lg bg-slate-100 px-4 py-3 text-sm text-slate-500">
          This flag has been resolved as{" "}
          <span className="font-semibold">{flag.status.replace(/_/g, " ")}</span>.
        </div>
      )}
    </div>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function TheftPage() {
  const [flags, setFlags] = useState<TheftFlag[]>([]);
  const [stats, setStats] = useState<TheftStats | null>(null);
  const [selected, setSelected] = useState<TheftFlag | null>(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("ALL");
  const [methodFilter, setMethodFilter] = useState<MethodFilter>("ALL");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [flagsRes, statsRes] = await Promise.allSettled([
        fetchAPI("/theft/flags", { status: "NEW", min_confidence: "0" }),
        fetchAPI("/theft/stats"),
      ]);
      if (flagsRes.status === "fulfilled") {
        const data = Array.isArray(flagsRes.value) ? flagsRes.value : flagsRes.value?.detections ?? [];
        setFlags(data);
      }
      if (statsRes.status === "fulfilled") setStats(statsRes.value);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleScan = async () => {
    setScanning(true);
    try {
      await postAPI("/theft/scan", {});
      await loadData();
    } finally {
      setScanning(false);
    }
  };

  const filteredFlags = flags.filter((f) => {
    if (statusFilter !== "ALL" && f.status !== statusFilter) return false;
    if (methodFilter !== "ALL" && f.detection_method !== methodFilter) return false;
    return true;
  });

  const sortedFlags = [...filteredFlags].sort((a, b) => b.confidence_score - a.confidence_score);

  return (
    <div className="h-screen flex flex-col overflow-hidden">
      {/* Top bar */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 bg-white shrink-0 flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-red-600">
            <Shield size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900">Theft Investigation</h1>
            <p className="text-xs text-slate-500">Detection &amp; forensic analysis center</p>
          </div>
        </div>

        <div className="flex items-center gap-4 flex-wrap">
          {stats && (
            <div className="flex items-center gap-4 text-sm">
              <span>
                <span className="font-bold text-slate-800">{stats.total_flags}</span>{" "}
                <span className="text-slate-500">total flags</span>
              </span>
              <span>
                <span className="font-bold text-red-600">{stats.new}</span>{" "}
                <span className="text-slate-500">new</span>
              </span>
              <span>
                <span className="font-bold text-red-700">
                  ₹{stats.total_estimated_loss_inr.toLocaleString("en-IN")}
                </span>{" "}
                <span className="text-slate-500">est. at risk</span>
              </span>
            </div>
          )}
          <button
            onClick={handleScan}
            disabled={scanning}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60 transition-colors"
          >
            <RefreshCw size={15} className={scanning ? "animate-spin" : ""} />
            {scanning ? "Scanning…" : "Run Scan"}
          </button>
        </div>
      </div>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left: flag list */}
        <div className="w-[35%] border-r border-slate-200 flex flex-col bg-slate-50 shrink-0">
          {/* Filters */}
          <div className="px-4 py-3 border-b border-slate-200 bg-white space-y-2">
            <div className="flex gap-1.5 flex-wrap">
              {(["ALL", "NEW", "INVESTIGATING", "CONFIRMED", "FALSE_POSITIVE"] as StatusFilter[]).map(
                (s) => (
                  <button
                    key={s}
                    onClick={() => setStatusFilter(s)}
                    className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors ${
                      statusFilter === s
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {s.replace(/_/g, " ")}
                  </button>
                )
              )}
            </div>
            <div className="flex gap-1.5 flex-wrap">
              {(["ALL", "RULE", "STATISTICAL", "ML"] as MethodFilter[]).map((m) => (
                <button
                  key={m}
                  onClick={() => setMethodFilter(m)}
                  className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors ${
                    methodFilter === m
                      ? "bg-slate-700 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          {/* Flag cards */}
          <div className="flex-1 overflow-y-auto p-3 space-y-2">
            {loading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="h-24 rounded-lg bg-slate-200 animate-pulse" />
              ))
            ) : sortedFlags.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-center p-6">
                <Shield size={40} className="text-slate-300 mb-3" />
                <p className="text-sm font-semibold text-slate-500">No flags found</p>
                <p className="text-xs text-slate-400 mt-1">
                  Run a scan to detect suspicious meters, or adjust your filters.
                </p>
                <button
                  onClick={handleScan}
                  disabled={scanning}
                  className="mt-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
                >
                  <RefreshCw size={14} className={scanning ? "animate-spin" : ""} />
                  {scanning ? "Scanning…" : "Run your first scan"}
                </button>
              </div>
            ) : (
              sortedFlags.map((flag) => (
                <FlagCard
                  key={flag.flag_id}
                  flag={flag}
                  selected={selected?.flag_id === flag.flag_id}
                  onClick={() => setSelected(flag)}
                />
              ))
            )}
          </div>

          {!loading && sortedFlags.length > 0 && (
            <div className="px-4 py-2 border-t border-slate-200 bg-white">
              <p className="text-xs text-slate-400">{sortedFlags.length} flag(s) shown</p>
            </div>
          )}
        </div>

        {/* Right: investigation panel */}
        <div className="flex-1 bg-white overflow-hidden">
          {selected ? (
            <InvestigationPanel
              key={selected.flag_id}
              flag={selected}
              onAction={() => {
                loadData();
                setSelected(null);
              }}
            />
          ) : (
            <div className="h-full flex flex-col items-center justify-center text-center p-8">
              <div className="w-16 h-16 rounded-full bg-slate-100 flex items-center justify-center mb-4">
                <Shield size={28} className="text-slate-300" />
              </div>
              <p className="text-base font-semibold text-slate-500">Select a flag to investigate</p>
              <p className="text-sm text-slate-400 mt-1">
                Click any flag on the left to view evidence and take action.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
