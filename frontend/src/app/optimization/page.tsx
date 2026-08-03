"use client";

import { useEffect, useState } from "react";
import { fetchAPI } from "@/lib/api";
import KPICard from "@/components/KPICard";
import { Lightbulb, IndianRupee, CheckSquare, Square } from "lucide-react";

interface Recommendation {
  priority: number;
  category: string;
  title: string;
  description: string;
  impact: "HIGH" | "MEDIUM" | "LOW";
  estimated_savings_inr: number;
  action_items: string[];
}

interface OptimizationSummary {
  total_recommendations: number;
  total_potential_savings_inr: number;
  by_category?: Record<string, number>;
  by_priority?: Record<string, number>;
}

const CATEGORY_LABELS: Record<string, string> = {
  all: "All",
  loss_reduction: "Loss Reduction",
  theft: "Theft",
  transformer: "Transformer",
  load_balance: "Load Balance",
  solar: "Solar",
  ev: "EV",
};

const PRIORITY_COLORS: Record<number, string> = {
  1: "bg-red-600 text-white",
  2: "bg-orange-500 text-white",
  3: "bg-amber-500 text-white",
  4: "bg-blue-500 text-white",
  5: "bg-slate-500 text-white",
};

const IMPACT_COLORS: Record<string, string> = {
  HIGH: "bg-red-100 text-red-700",
  MEDIUM: "bg-amber-100 text-amber-700",
  LOW: "bg-green-100 text-green-700",
};

export default function OptimizationPage() {
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [summary, setSummary] = useState<OptimizationSummary | null>(null);
  const [activeCategory, setActiveCategory] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [checked, setChecked] = useState<Record<string, boolean>>({});

  useEffect(() => {
    fetchAPI("/optimization/recommendations")
      .then((data) => {
        const recs: Recommendation[] = Array.isArray(data)
          ? data
          : data?.recommendations ?? [];
        recs.sort((a, b) => a.priority - b.priority);
        setRecommendations(recs);
        if (data?.summary) setSummary(data.summary);
      })
      .catch(() => setError("Failed to load optimization recommendations."))
      .finally(() => setLoading(false));
  }, []);

  const categories = [
    "all",
    ...Array.from(new Set(recommendations.map((r) => r.category.toLowerCase()))),
  ];

  const filtered =
    activeCategory === "all"
      ? recommendations
      : recommendations.filter(
          (r) => r.category.toLowerCase() === activeCategory
        );

  const totalSavings =
    summary?.total_potential_savings_inr ??
    recommendations.reduce((s, r) => s + r.estimated_savings_inr, 0);

  function toggleItem(key: string) {
    setChecked((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-slate-500 text-sm">Loading optimization recommendations...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-violet-100">
          <Lightbulb size={22} className="text-violet-600" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Grid Optimization</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            AI-generated recommendations to reduce losses, improve reliability and maximize revenue
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <KPICard
          title="Total Recommendations"
          value={summary?.total_recommendations ?? recommendations.length}
          subtitle="Actionable optimization opportunities"
          color="indigo"
          icon={<Lightbulb size={20} />}
        />
        <KPICard
          title="Total Potential Savings"
          value={`₹${totalSavings.toLocaleString("en-IN")}`}
          subtitle="Estimated annual savings if all implemented"
          color="green"
          icon={<IndianRupee size={20} />}
        />
      </div>

      {/* Category Filter */}
      <div className="flex flex-wrap gap-2">
        {categories.map((cat) => (
          <button
            key={cat}
            onClick={() => setActiveCategory(cat)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              activeCategory === cat
                ? "bg-indigo-600 text-white"
                : "bg-white border border-slate-200 text-slate-600 hover:border-indigo-300 hover:text-indigo-600"
            }`}
          >
            {CATEGORY_LABELS[cat] ?? cat.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
            {activeCategory === cat && (
              <span className="ml-2 text-indigo-200 font-normal text-xs">{filtered.length}</span>
            )}
          </button>
        ))}
      </div>

      {/* Recommendation Cards */}
      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-400 text-sm">
          No recommendations in this category.
        </div>
      ) : (
        <div className="space-y-4">
          {filtered.map((rec, ri) => {
            const priorityBadge = PRIORITY_COLORS[rec.priority] ?? "bg-slate-400 text-white";
            const impactBadge = IMPACT_COLORS[rec.impact] ?? "bg-slate-100 text-slate-600";
            return (
              <div
                key={ri}
                className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
              >
                {/* Header */}
                <div className="flex flex-wrap items-start gap-3">
                  <span
                    className={`inline-flex items-center justify-center w-8 h-8 rounded-lg text-xs font-bold shrink-0 ${priorityBadge}`}
                  >
                    P{rec.priority}
                  </span>
                  <div className="flex-1 min-w-0">
                    <p className="font-bold text-slate-900 text-base leading-snug">{rec.title}</p>
                    <div className="flex flex-wrap items-center gap-2 mt-1">
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-xs font-medium">
                        {rec.category.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                      </span>
                      <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${impactBadge}`}>
                        {rec.impact} Impact
                      </span>
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="text-xs text-slate-400 mb-0.5">Est. Annual Savings</p>
                    <p className="text-lg font-bold text-green-700">
                      ₹{rec.estimated_savings_inr.toLocaleString("en-IN")}
                    </p>
                  </div>
                </div>

                {/* Description */}
                <p className="text-sm text-slate-600 leading-relaxed">{rec.description}</p>

                {/* Action Items */}
                {rec.action_items && rec.action_items.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
                      Action Items
                    </p>
                    <ul className="space-y-1.5">
                      {rec.action_items.map((item, ai) => {
                        const key = `${ri}-${ai}`;
                        const done = checked[key];
                        return (
                          <li
                            key={ai}
                            className="flex items-start gap-2.5 cursor-pointer group"
                            onClick={() => toggleItem(key)}
                          >
                            {done ? (
                              <CheckSquare size={16} className="text-green-500 mt-0.5 shrink-0" />
                            ) : (
                              <Square size={16} className="text-slate-300 group-hover:text-slate-400 mt-0.5 shrink-0" />
                            )}
                            <span
                              className={`text-sm transition-colors ${
                                done ? "line-through text-slate-400" : "text-slate-700"
                              }`}
                            >
                              {item}
                            </span>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
