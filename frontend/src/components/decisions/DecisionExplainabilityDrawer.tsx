"use client";

import { useEffect, useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Info,
  RefreshCcw,
  Sparkles,
  X,
  Zap,
} from "lucide-react";

import { formatCost, formatDatetime } from "@/lib/ux";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

type ExplainabilityResponse = {
  card_id: string;
  is_simulated: boolean;
  is_actionable: boolean;
  pm_summary: {
    verdict: string;
    risk_level: "Low" | "Medium" | "High" | "Critical";
    urgency: "Immediate" | "Soon" | "Planned" | "OK";
    estimated_cost_usd: number;
    recommended_action: string;
    llm_narrative: string | null;
  };
  why_this_recommendation: Array<{
    rank: number;
    factor: string;
    contribution_statement: string;
    impact_direction: "increases_risk" | "decreases_risk" | "increases_cost" | "neutral";
  }>;
  flip_conditions: Array<{
    condition_statement: string;
    threshold_field: string;
    threshold_value: number;
    current_value: number;
  }>;
  assumptions: {
    service_level_pct: number | null;
    service_level_rationale: string;
    safety_stock_formula_readable: string | null;
    safety_stock_method_used: "z_score" | "variance_multiplier";
    base_lead_time_days: number | null;
    effective_lead_time_days: number | null;
    lead_time_adjustment_reason: string | null;
    forecast_method: string;
    forecast_horizon_days: number;
    risk_inflation_multiplier: number | null;
    risk_inflation_reason: string | null;
  };
  alternatives: Array<{
    rank: number;
    action_label: string;
    cost_effect_usd: number;
    risk_effect: number;
    visual_label: "Lower cost" | "Lower risk" | "Balanced";
    tradeoff_statement: string;
  }>;
  historical_baseline: {
    previous_stockout_estimate_days: number | null;
    current_stockout_estimate_days: number;
    previous_reorder_cost_usd: number | null;
    current_reorder_cost_usd: number;
    previous_supplier_risk_tier: string | null;
    current_supplier_risk_tier: string;
    baseline_label: string;
  };
  data_freshness: {
    inventory_last_updated: string | null;
    supplier_last_updated: string | null;
    forecast_last_run: string | null;
    risk_score_last_computed: string | null;
    overall_freshness_label: "Fresh" | "Stale" | "Unavailable";
  };
  generated_at: string;
  generation_method: "rule_based" | "rule_based_with_llm";
};

type DecisionExplainabilityDrawerProps = {
  cardId: string;
  isSimulated: boolean;
  isOpen: boolean;
  onClose: () => void;
};

function impactIcon(direction: ExplainabilityResponse["why_this_recommendation"][number]["impact_direction"]) {
  if (direction === "increases_risk" || direction === "increases_cost") {
    return <ArrowUp className="h-4 w-4 text-red-400" />;
  }
  if (direction === "decreases_risk") {
    return <ArrowDown className="h-4 w-4 text-green-400" />;
  }
  return <ArrowRight className="h-4 w-4 text-gray-500" />;
}

function summaryTone(level: ExplainabilityResponse["pm_summary"]["risk_level"]) {
  if (level === "Critical") return "border-red-500/30 bg-red-500/10 text-red-300";
  if (level === "High") return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  if (level === "Medium") return "border-blue-500/30 bg-blue-500/10 text-blue-300";
  return "border-green-500/30 bg-green-500/10 text-green-300";
}

function freshnessTone(label: ExplainabilityResponse["data_freshness"]["overall_freshness_label"]) {
  if (label === "Fresh") return "border-green-500/30 bg-green-500/10 text-green-300";
  if (label === "Stale") return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  return "border-red-500/30 bg-red-500/10 text-red-300";
}

function alternativeTone(label: ExplainabilityResponse["alternatives"][number]["visual_label"]) {
  if (label === "Lower cost") return "border-green-500/30 text-green-300";
  if (label === "Lower risk") return "border-blue-500/30 text-blue-300";
  return "border-white/15 text-gray-300";
}

function friendlyValue(value: string | number | null | undefined, suffix = "") {
  if (value === null || value === undefined || value === "") {
    return "Unavailable from current run";
  }
  return `${value}${suffix}`;
}

function SectionSkeleton() {
  return (
    <div className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
      <div className="h-4 w-40 animate-pulse rounded bg-white/10" />
      <div className="h-5 w-full animate-pulse rounded bg-white/10" />
      <div className="h-5 w-[85%] animate-pulse rounded bg-white/10" />
      <div className="h-5 w-[70%] animate-pulse rounded bg-white/10" />
    </div>
  );
}

export function DecisionExplainabilityDrawer({
  cardId,
  isSimulated,
  isOpen,
  onClose,
}: DecisionExplainabilityDrawerProps) {
  const [data, setData] = useState<ExplainabilityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) {
      return undefined;
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const controller = new AbortController();

    async function loadExplainability() {
      setLoading(true);
      setError(null);
      setData(null);

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/explain/${encodeURIComponent(cardId)}?include_llm=true`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error("Explanation unavailable");
        }

        const payload = (await response.json()) as ExplainabilityResponse;
        setData(payload);
      } catch (caughtError) {
        if (controller.signal.aborted) {
          return;
        }
        const message = caughtError instanceof Error ? caughtError.message : "Explanation unavailable";
        setError(message);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void loadExplainability();
    return () => controller.abort();
  }, [cardId, isOpen]);

  const freshnessRows = useMemo(
    () =>
      data
        ? [
            ["Inventory data", data.data_freshness.inventory_last_updated],
            ["Supplier data", data.data_freshness.supplier_last_updated],
            ["Forecast", data.data_freshness.forecast_last_run],
            ["Risk score", data.data_freshness.risk_score_last_computed],
          ]
        : [],
    [data],
  );

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-[70]">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <aside className="absolute right-0 top-0 h-full w-full max-w-2xl overflow-y-auto border-l border-white/10 bg-[#111827] shadow-2xl transition-transform duration-200 ease-out">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-white/10 bg-[#111827]/95 px-5 py-4 backdrop-blur">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-gray-500">Explainability</p>
            <h2 className="mt-1 text-lg font-semibold text-white">Decision rationale</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-white/10 p-2 text-gray-400 transition-colors hover:bg-white/5 hover:text-white"
            aria-label="Close explainability drawer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          {isSimulated ? (
            <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="flex items-center gap-2 font-medium">
                    <Zap className="h-4 w-4" />
                    Simulated explanation - not affecting live decisions
                  </p>
                  <p className="mt-1 text-xs text-amber-100/70">This drawer is read-only and does not route into the live approval workflow.</p>
                </div>
              </div>
            </div>
          ) : null}

          {loading ? (
            <>
              <SectionSkeleton />
              <SectionSkeleton />
              <SectionSkeleton />
              <SectionSkeleton />
              <SectionSkeleton />
            </>
          ) : error ? (
            <div className="rounded-2xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
              Explanation unavailable
            </div>
          ) : data ? (
            <>
              <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <p className="text-xs uppercase tracking-[0.2em] text-gray-500">PM summary</p>
                <h3 className="mt-3 text-xl font-semibold text-white">{data.pm_summary.verdict}</h3>
                <div className="mt-4 flex flex-wrap gap-2">
                  <span className={`rounded-full border px-3 py-1 text-xs font-medium ${summaryTone(data.pm_summary.risk_level)}`}>
                    Risk: {data.pm_summary.risk_level}
                  </span>
                  <span className="rounded-full border border-white/15 bg-white/[0.04] px-3 py-1 text-xs font-medium text-gray-200">
                    Urgency: {data.pm_summary.urgency}
                  </span>
                  <span className="rounded-full border border-white/15 bg-white/[0.04] px-3 py-1 text-xs font-medium text-gray-200">
                    Est. cost: {formatCost(data.pm_summary.estimated_cost_usd)}
                  </span>
                  <span className="rounded-full border border-white/15 bg-white/[0.04] px-3 py-1 text-xs font-medium text-gray-200">
                    Action: {data.pm_summary.recommended_action}
                  </span>
                </div>
                {data.pm_summary.llm_narrative ? (
                  <div className="mt-4 rounded-xl border border-white/10 bg-black/20 p-4 text-sm italic text-gray-300">
                    <p className="mb-2 flex items-center gap-2 text-xs not-italic uppercase tracking-[0.2em] text-gray-500">
                      <Sparkles className="h-3.5 w-3.5" />
                      AI-assisted summary
                    </p>
                    <p>{data.pm_summary.llm_narrative}</p>
                  </div>
                ) : null}
              </section>

              <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <p className="text-xs uppercase tracking-[0.2em] text-gray-500">Why this recommendation</p>
                <div className="mt-4 space-y-3">
                  {data.why_this_recommendation.map((factor) => (
                    <div key={`${factor.rank}-${factor.factor}`} className="rounded-xl border border-white/10 bg-black/20 p-4">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-white">
                            <span className="mr-2 inline-flex h-6 w-6 items-center justify-center rounded-full border border-white/15 text-xs text-gray-300">
                              {factor.rank}
                            </span>
                            {factor.factor}
                          </p>
                          <p className="mt-2 text-sm text-gray-400">{factor.contribution_statement}</p>
                        </div>
                        {impactIcon(factor.impact_direction)}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mt-5 rounded-xl border border-white/10 bg-black/20 p-4">
                  <p className="text-xs uppercase tracking-[0.2em] text-gray-500">What would change this</p>
                  <div className="mt-3 space-y-2">
                    {data.flip_conditions.map((condition) => (
                      <p key={`${condition.threshold_field}-${condition.threshold_value}`} className="text-sm text-gray-300">
                        &rarr; {condition.condition_statement}
                      </p>
                    ))}
                  </div>
                </div>
              </section>

              <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <p className="text-xs uppercase tracking-[0.2em] text-gray-500">How this was calculated</p>
                <div className="mt-4 grid gap-3 md:grid-cols-2">
                  <div className="rounded-xl border border-white/10 bg-black/20 p-4">
                    <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Service level</p>
                    <p className="mt-2 text-sm text-white">
                      {data.assumptions.service_level_pct !== null
                        ? `${data.assumptions.service_level_pct.toFixed(0)}%`
                        : "Unavailable from current run"}
                    </p>
                    <p className="mt-1 text-xs text-gray-500">{data.assumptions.service_level_rationale}</p>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-black/20 p-4">
                    <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Forecast method</p>
                    <p className="mt-2 text-sm text-white">
                      {data.assumptions.forecast_method} · {data.assumptions.forecast_horizon_days}-day horizon
                    </p>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-black/20 p-4 md:col-span-2">
                    <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Safety stock</p>
                    <p className="mt-2 text-sm text-white">
                      {data.assumptions.safety_stock_formula_readable ?? "Unavailable from current run"}
                    </p>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-black/20 p-4">
                    <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Lead time</p>
                    <p className="mt-2 text-sm text-white">
                      {friendlyValue(data.assumptions.base_lead_time_days, " days")} base &rarr;{" "}
                      {friendlyValue(data.assumptions.effective_lead_time_days, " days")} effective
                    </p>
                    <p className="mt-1 text-xs text-gray-500">
                      {data.assumptions.lead_time_adjustment_reason ?? "Unavailable from current run"}
                    </p>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-black/20 p-4">
                    <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Risk inflation</p>
                    <p className="mt-2 text-sm text-white">
                      {data.assumptions.risk_inflation_multiplier !== null
                        ? `${data.assumptions.risk_inflation_multiplier.toFixed(2)}x multiplier`
                        : "Unavailable from current run"}
                    </p>
                    <p className="mt-1 text-xs text-gray-500">
                      {data.assumptions.risk_inflation_reason ?? "Unavailable from current run"}
                    </p>
                  </div>
                </div>
              </section>

              <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <p className="text-xs uppercase tracking-[0.2em] text-gray-500">Top alternatives</p>
                <div className="mt-4 space-y-3">
                  {data.alternatives.map((alternative) => (
                    <div key={alternative.rank} className="rounded-xl border border-white/10 bg-black/20 p-4">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="text-sm font-semibold text-white">
                            {alternative.rank}. {alternative.action_label}
                          </p>
                          <span className={`mt-2 inline-flex rounded-full border px-2.5 py-0.5 text-xs ${alternativeTone(alternative.visual_label)}`}>
                            {alternative.visual_label}
                          </span>
                        </div>
                      </div>
                      <div className="mt-4 grid gap-3 md:grid-cols-2">
                        <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                          <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Cost effect</p>
                          <p className={`mt-2 text-sm font-medium ${alternative.cost_effect_usd <= 0 ? "text-green-300" : "text-red-300"}`}>
                            {alternative.cost_effect_usd <= 0 ? "−" : "+"}
                            {formatCost(Math.abs(alternative.cost_effect_usd))}
                            {alternative.cost_effect_usd <= 0 ? " less" : " more"}
                          </p>
                        </div>
                        <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                          <p className="text-xs uppercase tracking-[0.18em] text-gray-500">Risk effect</p>
                          <p className={`mt-2 text-sm font-medium ${alternative.risk_effect <= 0 ? "text-blue-300" : "text-red-300"}`}>
                            {alternative.risk_effect <= 0 ? "" : "+"}
                            {alternative.risk_effect} pts
                            {alternative.risk_effect <= 0 ? " lower" : " higher"}
                          </p>
                        </div>
                      </div>
                      <p className="mt-3 text-sm text-gray-400">{alternative.tradeoff_statement}</p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <p className="text-xs uppercase tracking-[0.2em] text-gray-500">Data freshness</p>
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  <span className={`rounded-full border px-3 py-1 text-xs font-medium ${freshnessTone(data.data_freshness.overall_freshness_label)}`}>
                    {data.data_freshness.overall_freshness_label}
                  </span>
                  <span className="text-xs text-gray-500">{data.historical_baseline.baseline_label}</span>
                  <span className="text-xs text-gray-500">Generated {formatDatetime(data.generated_at)}</span>
                </div>
                <div className="mt-4 space-y-3">
                  {freshnessRows.map(([label, value]) => (
                    <div key={label} className="flex items-center justify-between gap-3 border-b border-white/5 pb-3 text-sm">
                      <span className="text-gray-400">{label}</span>
                      <span className="text-white">{value ? formatDatetime(value) : "Unavailable"}</span>
                    </div>
                  ))}
                </div>
              </section>
            </>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
