"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import DataTable from "@/components/DataTable";
import { Search } from "lucide-react";

interface Meter {
  id: string;
  serial_number: string;
  meter_type: string;
  status: string;
  feeder_id?: string;
  transformer_id?: string;
  [key: string]: unknown;
}

export default function MetersPage() {
  const [meters, setMeters] = useState<Meter[]>([]);
  const [filtered, setFiltered] = useState<Meter[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchAPI("/meters")
      .then((data) => {
        const list = Array.isArray(data) ? data : data?.meters ?? [];
        setMeters(list);
        setFiltered(list);
      })
      .catch(() => setError("Failed to load meters"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let result = meters;
    if (search) {
      const q = search.toLowerCase();
      result = result.filter(
        (m) =>
          m.serial_number?.toLowerCase().includes(q) ||
          m.meter_type?.toLowerCase().includes(q) ||
          m.id?.toLowerCase().includes(q)
      );
    }
    if (statusFilter !== "all") {
      result = result.filter((m) => m.status === statusFilter);
    }
    setFiltered(result);
  }, [search, statusFilter, meters]);

  const statuses = ["all", ...Array.from(new Set(meters.map((m) => m.status).filter(Boolean)))];

  const columns = [
    { key: "serial_number", header: "Serial Number" },
    { key: "meter_type", header: "Type" },
    {
      key: "status",
      header: "Status",
      render: (row: Meter) => (
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
            row.status === "active"
              ? "bg-green-100 text-green-700"
              : row.status === "inactive"
              ? "bg-slate-100 text-slate-600"
              : "bg-red-100 text-red-700"
          }`}
        >
          {row.status ?? "unknown"}
        </span>
      ),
    },
    {
      key: "feeder_id",
      header: "Feeder ID",
      render: (row: Meter) => row.feeder_id ?? <span className="text-slate-300">—</span>,
    },
    {
      key: "transformer_id",
      header: "Distribution Transformer",
      render: (row: Meter) => row.transformer_id ?? <span className="text-slate-300">—</span>,
    },
  ];

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Meters</h1>
        <p className="text-sm text-slate-500 mt-1">
          All registered smart meters in your network
        </p>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search
            size={16}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            type="text"
            placeholder="Search by serial, type, or ID…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="text-sm border border-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
        >
          {statuses.map((s) => (
            <option key={s} value={s}>
              {s === "all" ? "All Statuses" : s.charAt(0).toUpperCase() + s.slice(1)}
            </option>
          ))}
        </select>
      </div>

      {loading && (
        <div className="text-slate-400 text-sm py-8 text-center">Loading meters…</div>
      )}
      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {!loading && (
        <>
          <p className="text-sm text-slate-500">
            Showing {filtered.length} of {meters.length} meters
          </p>
          <DataTable
            columns={columns}
            data={filtered}
            emptyMessage="No meters found."
          />
        </>
      )}
    </div>
  );
}
