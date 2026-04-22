"use client";

import { CalendarClock } from "lucide-react";

import { AlternativeCard } from "@/components/decisions/AlternativeCard";
import { ConfidenceBar } from "@/components/decisions/ConfidenceBar";
import { EvidenceChips } from "@/components/decisions/EvidenceChips";
import { WorkflowTimeline } from "@/components/decisions/WorkflowTimeline";
import { RiskTierBadge } from "@/lib/riskTierColors";
import type { DecisionCard, DecisionStatus, WorkflowHistoryEntry } from "@/types/decisionCard";

type DecisionDetailWorkspaceProps = {
  card: DecisionCard | null;
  status: DecisionStatus | null;
  history: WorkflowHistoryEntry[];
  loading: boolean;
  error: string | null;
  onApprove: () => void;
  onReject: () => void;
  actionDisabled: boolean;
  actionError: string | null;
};

function urgencyToneClasses(urgency: string) {
  if (urgency === "Critical") return "border-red-500/30 bg-red-500/10 text-red-300";
  if (urgency === "High") return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  if (urgency === "Medium") return "border-blue-500/30 bg-blue-500/10 text-blue-300";
  return "border-green-500/30 bg-green-500/10 text-green-300";
}

function statusBadgeClasses(status: DecisionStatus) {
  if (status === "approved") return "border-green-500/30 bg-green-500/15 text-green-300";
  if (status === "rejected") return "border-red-500/30 bg-red-500/15 text-red-300";
  return "border-blue-500/30 bg-blue-500/15 text-blue-300";
}

function formatCurrency(value: number, currency: string) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
}

function statusBanner(status: DecisionStatus) {
  if (status === "approved") {
    return "Approved: this recommendation was confirmed.";
  }

  if (status === "rejected") {
    return "Rejected: this recommendation was declined.";
  }

  return "";
}

export function DecisionDetailWorkspace({
  card,
  status,
  history,
  loading,
  error,
  onApprove,
  onReject,
  actionDisabled,
  actionError,
}: DecisionDetailWorkspaceProps) {
  if (!card) {
    return (
      <div className="flex h-full min-h-[520px] items-center justify-center rounded-2xl border border-white/10 bg-white/5 p-8 text-center shadow-[0_18px_50px_rgba(0,0,0,0.16)]">
        <div>
          <p className="text-lg font-medium text-white">Select a decision card to review details</p>
          <p className="mt-2 text-sm text-gray-400">Use the left panel to choose an active or resolved recommendation.</p>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="space-y-4 rounded-2xl border border-white/10 bg-white/5 p-6 shadow-[0_18px_50px_rgba(0,0,0,0.16)]">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="h-20 animate-pulse rounded-xl bg-white/10" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-red-500/20 bg-red-500/5 p-6 text-sm text-red-300 shadow-[0_18px_50px_rgba(0,0,0,0.16)]">
        {error}
      </div>
    );
  }

  const currentStatus = status ?? card.status;

  return (
    <div className="animate-[fade-in_150ms_ease-out] space-y-5 rounded-2xl border border-white/10 bg-white/5 p-6 shadow-[0_18px_50px_rgba(0,0,0,0.16)]">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-2xl font-semibold text-white">{card.sku_name}</h2>
            <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${urgencyToneClasses(card.operational_impact.urgency_tier)}`}>
              {card.operational_impact.urgency_tier}
            </span>
            <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusBadgeClasses(currentStatus)}`}>
              {currentStatus === "pending" ? "Pending" : currentStatus === "approved" ? "Approved" : "Rejected"}
            </span>
          </div>
          <p className="mt-2 text-xs text-gray-500">{card.card_id}</p>
        </div>
        <div className="text-right text-xs text-gray-400">
          <div className="flex items-center justify-end gap-2">
            <CalendarClock className="h-3.5 w-3.5" />
            <span>
              {new Date(card.generated_at).toLocaleString("en-GB", {
                day: "2-digit",
                month: "short",
                year: "numeric",
                hour: "2-digit",
                minute: "2-digit",
              })}
            </span>
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Priority</p>
          <p className="mt-2 text-2xl font-semibold text-white">{card.priority_score.toFixed(1)}</p>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Confidence</p>
          <p className="mt-2 text-2xl font-semibold text-white">{card.confidence_score.toFixed(2)}</p>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Stockout</p>
          <p className="mt-2 text-2xl font-semibold text-white">{card.operational_impact.days_until_stockout}d</p>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">At risk</p>
          <p className="mt-2 text-2xl font-semibold text-white">
            {formatCurrency(card.financial_impact.estimated_revenue_at_risk || card.financial_impact.estimated_reorder_cost, card.financial_impact.currency)}
          </p>
        </div>
      </section>

      <section className="space-y-2">
        <p className="text-sm font-semibold text-white">Issue</p>
        <p className="text-base leading-7 text-gray-200">{card.issue}</p>
      </section>

      <section className="space-y-2">
        <p className="text-sm font-semibold text-white">Recommended Action</p>
        <p className="text-base font-semibold text-primary">{card.recommended_action}</p>
        <p className="text-sm leading-7 text-gray-300">{card.recommendation_detail}</p>
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Confidence</p>
        <ConfidenceBar value={card.confidence_score} />
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Signal Evidence</p>
        <EvidenceChips
          demandTrend={card.demand_trend}
          supplierRiskTier={card.operational_impact.supplier_risk_tier}
          forecastConfidence={card.forecast_confidence}
          warningsCount={card.warnings.length}
        />
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Financial Impact</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Revenue at Risk</p>
            <p className="mt-3 text-3xl font-semibold text-red-400">
              {formatCurrency(card.financial_impact.estimated_revenue_at_risk, card.financial_impact.currency)}
            </p>
            <p className="mt-2 text-xs text-gray-500">if stockout occurs before reorder arrives</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Estimated Reorder Cost</p>
            <p className="mt-3 text-3xl font-semibold text-white">
              {formatCurrency(card.financial_impact.estimated_reorder_cost, card.financial_impact.currency)}
            </p>
            <p className="mt-2 text-xs text-gray-500">based on EOQ reorder quantity</p>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Operational Impact</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Days Until Stockout</p>
            <p className="mt-3 text-2xl font-semibold text-white">{card.operational_impact.days_until_stockout}</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Urgency Tier</p>
            <div className="mt-3">
              <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${urgencyToneClasses(card.operational_impact.urgency_tier)}`}>
                {card.operational_impact.urgency_tier}
              </span>
            </div>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Adjusted Lead Time</p>
            <p className="mt-3 text-2xl font-semibold text-white">{card.operational_impact.lead_time_days_adjusted.toFixed(1)} days</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <p className="text-sm text-gray-400">Supplier Risk Tier</p>
            <div className="mt-3">
              <RiskTierBadge tier={card.operational_impact.supplier_risk_tier} />
            </div>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Alternative Actions</p>
        <div className="space-y-3">
          {card.alternatives.map((alternative) => (
            <AlternativeCard key={alternative.action_id} alternative={alternative} />
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Workflow Action</p>
        {currentStatus === "pending" ? (
          <div className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                disabled={actionDisabled}
                onClick={onApprove}
                className="rounded-lg bg-green-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-green-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Approve
              </button>
              <button
                type="button"
                disabled={actionDisabled}
                onClick={onReject}
                className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-sm font-medium text-red-200 transition-colors hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-60"
              >
                Reject
              </button>
            </div>
            {actionError ? <p className="text-sm text-red-300">{actionError}</p> : null}
          </div>
        ) : (
          <div className={`rounded-xl border px-4 py-3 text-sm ${currentStatus === "approved" ? "border-green-500/20 bg-green-500/10 text-green-200" : "border-red-500/20 bg-red-500/10 text-red-200"}`}>
            {statusBanner(currentStatus)}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <p className="text-sm font-semibold text-white">Workflow History</p>
        <WorkflowTimeline entries={history} />
      </section>

      {card.warnings.length > 0 ? (
        <section className="space-y-2">
          <p className="text-sm font-semibold text-white">Data Quality Notes</p>
          <div className="space-y-2">
            {card.warnings.map((warning) => (
              <p key={warning} className="text-sm text-amber-300">
                Warning: {warning}
              </p>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
