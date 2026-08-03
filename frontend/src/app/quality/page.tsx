"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import DataTable from "@/components/DataTable";
import { ShieldCheck, AlertTriangle, Gauge } from "lucide-react";

interface QualityOverview {
  total_meters: number;
  avg_quality_score: number;
  meters_below_80: number;
}

interface MeterQuality {
  meter_id: string;
  serial_number?: string;
  quality_score: number;
  missing_readings?: number;
  [key: string]: unknown;
}

interface QualityIssue {
  meter_id: string;
  issue_type: string;
  severity: string;
  detected_at: string;
  description?: string;
  [key: string]: unknown;
}

function qualityColor(score: number) {
  if (score >= 90) return "text-green-700 bg-green-100";
  if (score >= 80) return "text-amber-700 bg-amber-100";
  return "text-red-700 bg-red-100";
}

export default function QualityPage() {
  const [overview, setOverview] = useState<QualityOverview | null>(null);
  const [meters, setMeters] = useState<MeterQuality[]>([]);
  const [issues, setIssues] = useState<QualityIssue[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([
      fetchAPI("/quality/overview"),
      fetchAPI("/quality/meters"),
      fetchAPI("/quality/issues"),
    ]).then(([oRes, mRes, iRes]) => {
      if (oRes.status === "fulfilled") setOverview(oRes.value);
      if (mRes.status === "fulfilled")
        setMeters(
          Array.isArray(mRes.value) ? mRes.value : mRes.value?.meters ?? []
        );
      if (iRes.status === "fulfilled")
        setIssues(
          Array.isArray(iRes.value) ? iRes.value : iRes.value?.issues ?? []
        );
      setLoading(false);
    });
  }, []);

  // Sort meters by worst score first
  const sortedMeters = [...meters].sort((a, b) => a.quality_score - b.quality_score);

  const meterColumns = [
    {
      key: "serial_number",
      header: "Serial / ID",
      render: (row: MeterQuality) =>
        row.serial_number || row.meter_id,
    },
    {
      key: "quality_score",
      header: "Quality Score",
      render: (row: MeterQuality) => (
        <div className="flex items-center gap-2">
          <div className="flex-1 max-w-24 h-2 rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full ${
                row.quality_score >= 90
                  ? "bg-green-500"
                  : row.quality_score >= 80
                  ? "bg-amber-400"
                  : "bg-red-500"
              }`}
              style={{ width: `${Math.min(100, row.quality_score)}%` }}
            />
          </div>
          <span
            className={`text-xs font-bold px-2 py-0.5 rounded-full ${qualityColor(
              row.quality_score
            )}`}
          >
            {row.quality_score.toFixed(1)}%
          </span>
        </div>
      ),
    },
    {
      key: "missing_readings",
      header: "Missing Readings",
      render: (row: MeterQuality) =>
        row.missing_readings != null ? (
          <span className={row.missing_readings > 0 ? "text-red-600 font-medium" : "text-slate-400"}>
            {row.missing_readings}
          </span>
        ) : (
          <span className="text-slate-300">—</span>
        ),
    },
  ];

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
          {row.severity}
        </span>
      ),
    },
    {
      key: "description",
      header: "Description",
      render: (row: QualityIssue) =>
        row.description ?? <span className="text-slate-300">—</span>,
    },
    {
      key: "detected_at",
      header: "Detected At",
      render: (row: QualityIssue) =>
        row.detected_at
          ? new Date(row.detected_at).toLocaleString("en-IN")
          : "—",
    },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full min-h-screen">
        <div className="text-slate-500 text-sm">Loading quality data…</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Data Quality</h1>
        <p className="text-sm text-slate-500 mt-1">
          Monitor data completeness and integrity across your meter network
        </p>
      </div>

      {/* Overview KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KPICard
          title="Total Meters"
          value={overview?.total_meters ?? "—"}
          subtitle="Registered in system"
          color="indigo"
          icon={<Gauge size={20} />}
        />
        <KPICard
          title="Avg Quality Score"
          value={
            overview?.avg_quality_score != null
              ? `${overview.avg_quality_score.toFixed(1)}%`
              : "—"
          }
          subtitle="Across all meters"
          color={
            overview?.avg_quality_score != null
              ? overview.avg_quality_score >= 90
                ? "green"
                : overview.avg_quality_score >= 80
                ? "amber"
                : "red"
              : "slate"
          }
          icon={<ShieldCheck size={20} />}
        />
        <KPICard
          title="Below 80% Threshold"
          value={overview?.meters_below_80 ?? "—"}
          subtitle="Meters needing attention"
          color={
            overview?.meters_below_80 != null && overview.meters_below_80 > 0
              ? "red"
              : "green"
          }
          icon={<AlertTriangle size={20} />}
        />
      </div>

      {/* Per-meter quality table */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">
          Per-Meter Quality Scores{" "}
          <span className="text-slate-400 font-normal text-sm">
            (worst first)
          </span>
        </h2>
        <DataTable
          columns={meterColumns}
          data={sortedMeters}
          emptyMessage="No meter quality data available."
        />
      </div>

      {/* Issues log */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">
          Quality Issues Log
        </h2>
        <DataTable
          columns={issueColumns}
          data={issues}
          emptyMessage="No quality issues found."
        />
      </div>
    </div>
  );
}
