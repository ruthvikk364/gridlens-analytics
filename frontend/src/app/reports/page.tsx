"use client";

import { useEffect, useState, useRef } from "react";
import { fetchAPI } from "@/lib/api";
import { FileText, Download, X, Eye } from "lucide-react";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const TENANT_ID =
  process.env.NEXT_PUBLIC_TENANT_ID || "00000000-0000-0000-0000-000000000001";

interface ReportTemplate {
  type: string;
  name: string;
  formats: string[];
  description?: string;
}

interface GenerateState {
  type: string;
  format: string;
  start: string;
  end: string;
  loading: boolean;
  error: string | null;
}

interface JsonPreview {
  open: boolean;
  title: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any;
}

const FORMAT_COLORS: Record<string, string> = {
  xlsx: "bg-green-100 text-green-700",
  pdf: "bg-red-100 text-red-700",
  json: "bg-blue-100 text-blue-700",
  csv: "bg-amber-100 text-amber-700",
};

function defaultDateRange(): { start: string; end: string } {
  const end = new Date();
  const start = new Date();
  start.setFullYear(end.getFullYear() - 1);
  return {
    start: start.toISOString().split("T")[0],
    end: end.toISOString().split("T")[0],
  };
}

export default function ReportsPage() {
  const [templates, setTemplates] = useState<ReportTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [states, setStates] = useState<Record<string, GenerateState>>({});
  const [preview, setPreview] = useState<JsonPreview>({
    open: false,
    title: "",
    data: null,
  });
  const defaultRange = defaultDateRange();

  useEffect(() => {
    fetchAPI("/reports/templates")
      .then((data) => {
        const tmps: ReportTemplate[] = Array.isArray(data) ? data : data?.templates ?? [];
        setTemplates(tmps);
        // Initialize states for each template
        const init: Record<string, GenerateState> = {};
        tmps.forEach((t) => {
          init[t.type] = {
            type: t.type,
            format: t.formats[0] ?? "json",
            start: defaultRange.start,
            end: defaultRange.end,
            loading: false,
            error: null,
          };
        });
        setStates(init);
      })
      .catch(() => setError("Failed to load report templates."))
      .finally(() => setLoading(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function updateState(type: string, patch: Partial<GenerateState>) {
    setStates((prev) => ({
      ...prev,
      [type]: { ...prev[type], ...patch },
    }));
  }

  async function generateReport(t: ReportTemplate) {
    const s = states[t.type];
    if (!s) return;
    updateState(t.type, { loading: true, error: null });

    const url = new URL(`${API_BASE}/reports/generate`);
    url.searchParams.set("tenant_id", TENANT_ID);
    url.searchParams.set("report_type", t.type);
    url.searchParams.set("format", s.format);
    url.searchParams.set("start", `${s.start}T00:00:00Z`);
    url.searchParams.set("end", `${s.end}T23:59:59Z`);

    try {
      const res = await fetch(url.toString(), { method: "POST" });
      if (!res.ok) throw new Error(`Error ${res.status}`);

      if (s.format === "json") {
        const data = await res.json();
        setPreview({ open: true, title: t.name, data });
        updateState(t.type, { loading: false });
      } else {
        const blob = await res.blob();
        const objectUrl = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = objectUrl;
        a.download = `${t.type}_${s.start}_${s.end}.${s.format}`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(objectUrl);
        updateState(t.type, { loading: false });
      }
    } catch (err) {
      updateState(t.type, {
        loading: false,
        error: err instanceof Error ? err.message : "Failed to generate report",
      });
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading report templates...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-slate-100">
          <FileText size={22} className="text-slate-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Report Generator</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Generate and download analytics reports in multiple formats
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-700">
          {error}
        </div>
      )}

      {templates.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-400 text-sm">
          No report templates available.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {templates.map((t) => {
            const s = states[t.type];
            return (
              <div
                key={t.type}
                className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col gap-4"
              >
                {/* Report Header */}
                <div className="flex items-start gap-3">
                  <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-slate-100 shrink-0">
                    <FileText size={18} className="text-slate-500" />
                  </div>
                  <div className="min-w-0">
                    <p className="font-semibold text-slate-800 text-sm">{t.name}</p>
                    {t.description && (
                      <p className="text-xs text-slate-400 mt-0.5">{t.description}</p>
                    )}
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {t.formats.map((fmt) => (
                        <span
                          key={fmt}
                          className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold uppercase ${FORMAT_COLORS[fmt] ?? "bg-slate-100 text-slate-600"}`}
                        >
                          {fmt}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Format Selector */}
                <div className="space-y-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-500 mb-1">Format</label>
                    <select
                      className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      value={s?.format}
                      onChange={(e) => updateState(t.type, { format: e.target.value })}
                    >
                      {t.formats.map((fmt) => (
                        <option key={fmt} value={fmt}>
                          {fmt.toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Date Range */}
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-xs font-medium text-slate-500 mb-1">From</label>
                      <input
                        type="date"
                        className="w-full text-sm border border-slate-200 rounded-lg px-2 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        value={s?.start}
                        onChange={(e) => updateState(t.type, { start: e.target.value })}
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-500 mb-1">To</label>
                      <input
                        type="date"
                        className="w-full text-sm border border-slate-200 rounded-lg px-2 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        value={s?.end}
                        onChange={(e) => updateState(t.type, { end: e.target.value })}
                      />
                    </div>
                  </div>
                </div>

                {/* Error */}
                {s?.error && (
                  <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded px-2 py-1">
                    {s.error}
                  </p>
                )}

                {/* Generate Button */}
                <button
                  onClick={() => generateReport(t)}
                  disabled={s?.loading}
                  className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60 disabled:cursor-not-allowed transition-colors mt-auto"
                >
                  {s?.loading ? (
                    <span className="inline-flex items-center gap-2">
                      <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                      </svg>
                      Generating...
                    </span>
                  ) : s?.format === "json" ? (
                    <>
                      <Eye size={16} />
                      Preview JSON
                    </>
                  ) : (
                    <>
                      <Download size={16} />
                      Download {s?.format?.toUpperCase()}
                    </>
                  )}
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* JSON Preview Modal */}
      {preview.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[80vh] flex flex-col">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
              <div>
                <p className="font-semibold text-slate-800">{preview.title}</p>
                <p className="text-xs text-slate-400">JSON Preview</p>
              </div>
              <button
                onClick={() => setPreview((p) => ({ ...p, open: false }))}
                className="text-slate-400 hover:text-slate-700 transition-colors"
              >
                <X size={20} />
              </button>
            </div>
            <div className="flex-1 overflow-auto p-6">
              <pre className="text-xs text-slate-700 bg-slate-50 rounded-lg p-4 overflow-auto whitespace-pre-wrap">
                {JSON.stringify(preview.data, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
