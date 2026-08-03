"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import { ChevronDown, ChevronRight, GitBranch, Cpu, Gauge } from "lucide-react";

interface Feeder {
  id: string;
  name: string;
  status?: string;
  [key: string]: unknown;
}

interface DT {
  id: string;
  name?: string;
  [key: string]: unknown;
}

interface MeterNode {
  id: string;
  serial_number?: string;
  status?: string;
  [key: string]: unknown;
}

interface FeederTree {
  feeder: Feeder;
  transformers?: Array<{ dt: DT; meters: MeterNode[] }>;
}

function FeederRow({ feeder }: { feeder: Feeder }) {
  const [open, setOpen] = useState(false);
  const [tree, setTree] = useState<FeederTree | null>(null);
  const [loading, setLoading] = useState(false);

  const toggle = () => {
    if (!open && !tree) {
      setLoading(true);
      fetchAPI(`/feeders/${feeder.id}/tree`)
        .then((data) => setTree(data))
        .catch(() => setTree(null))
        .finally(() => setLoading(false));
    }
    setOpen((v) => !v);
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
      <button
        onClick={toggle}
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-slate-50 transition-colors text-left"
      >
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-indigo-100">
            <GitBranch size={16} className="text-indigo-600" />
          </div>
          <div>
            <p className="font-semibold text-slate-800">
              {feeder.name || feeder.id}
            </p>
            <p className="text-xs text-slate-400">ID: {feeder.id}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {feeder.status && (
            <span
              className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                feeder.status === "active"
                  ? "bg-green-100 text-green-700"
                  : "bg-slate-100 text-slate-500"
              }`}
            >
              {feeder.status}
            </span>
          )}
          {open ? (
            <ChevronDown size={16} className="text-slate-400" />
          ) : (
            <ChevronRight size={16} className="text-slate-400" />
          )}
        </div>
      </button>

      {open && (
        <div className="border-t border-slate-100 px-5 py-4 bg-slate-50">
          {loading && (
            <p className="text-sm text-slate-400">Loading topology…</p>
          )}
          {!loading && !tree && (
            <p className="text-sm text-slate-400">No topology data available.</p>
          )}
          {!loading && tree && (
            <div className="space-y-3">
              {(tree.transformers ?? []).length === 0 ? (
                <p className="text-sm text-slate-400">No distribution transformers.</p>
              ) : (
                (tree.transformers ?? []).map((dt, i) => (
                  <div
                    key={dt.dt?.id ?? i}
                    className="rounded-lg border border-slate-200 bg-white overflow-hidden"
                  >
                    <div className="flex items-center gap-2 px-4 py-3 bg-slate-100 border-b border-slate-200">
                      <Cpu size={14} className="text-slate-500" />
                      <span className="text-sm font-semibold text-slate-700">
                        DT: {dt.dt?.name || dt.dt?.id}
                      </span>
                      <span className="ml-auto text-xs text-slate-400">
                        {dt.meters?.length ?? 0} meters
                      </span>
                    </div>
                    <div className="divide-y divide-slate-100">
                      {(dt.meters ?? []).map((m, j) => (
                        <div
                          key={m.id ?? j}
                          className="flex items-center gap-2 px-4 py-2.5"
                        >
                          <Gauge size={13} className="text-slate-400" />
                          <span className="text-sm text-slate-600">
                            {m.serial_number || m.id}
                          </span>
                          {m.status && (
                            <span
                              className={`ml-auto text-xs px-1.5 py-0.5 rounded-full font-medium ${
                                m.status === "active"
                                  ? "bg-green-100 text-green-700"
                                  : "bg-slate-100 text-slate-500"
                              }`}
                            >
                              {m.status}
                            </span>
                          )}
                        </div>
                      ))}
                      {(dt.meters ?? []).length === 0 && (
                        <p className="px-4 py-2 text-xs text-slate-400">
                          No meters
                        </p>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function FeedersPage() {
  const [feeders, setFeeders] = useState<Feeder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchAPI("/feeders")
      .then((data) => {
        const list = Array.isArray(data) ? data : data?.feeders ?? [];
        setFeeders(list);
      })
      .catch(() => setError("Failed to load feeders"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Feeders</h1>
        <p className="text-sm text-slate-500 mt-1">
          Feeder → Distribution Transformer → Meter topology
        </p>
      </div>

      {loading && (
        <div className="text-slate-400 text-sm py-8 text-center">
          Loading feeders…
        </div>
      )}
      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {!loading && feeders.length === 0 && !error && (
        <div className="text-slate-400 text-sm py-8 text-center">
          No feeders found.
        </div>
      )}
      <div className="space-y-3">
        {feeders.map((f) => (
          <FeederRow key={f.id} feeder={f} />
        ))}
      </div>
    </div>
  );
}
