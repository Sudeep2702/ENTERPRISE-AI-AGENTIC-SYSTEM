"use client";

import { useRouter } from "next/navigation";
import { AlertTriangle, Clock3, Gauge, ShieldAlert } from "lucide-react";

import { confidenceTone } from "@/components/decisions/ConfidenceBar";
import { RiskTierBadge } from "@/lib/riskTierColors";
import { cn } from "@/lib/utils";
import type { DecisionCard, DecisionStatus, DecisionUrgency } from "@/types/decisionCard";

type DecisionCardItemProps = {
  card: DecisionCard;
  mode: "compact" | "full";
  isSelected?: boolean;
  onSelect?: (cardId: string) => void;
};

function urgencyBadgeClasses(urgency: DecisionUrgency) {
  if (urgency === "Critical") return "border-red-500/30 bg-red-500/10 text-red-300";
  if (urgency === "High") return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  if (urgency === "Medium" || urgency === "Overstock") return "border-blue-500/30 bg-blue-500/10 text-blue-300";
  return "border-green-500/30 bg-green-500/10 text-green-300";
}

function statusBadgeClasses(status: DecisionStatus) {
  if (status === "approved") return "border-green-500/30 bg-green-500/15 text-green-300";
  if (status === "rejected") return "border-red-500/30 bg-red-500/15 text-red-300";
  return "border-blue-500/30 bg-blue-500/15 text-blue-300";
}

function urgencyAccent(urgency: DecisionUrgency) {
  if (urgency === "Critical") return "border-l-red-500";
  if (urgency === "High") return "border-l-amber-400";
  if (urgency === "Medium" || urgency === "Overstock") return "border-l-blue-400";
  return "border-l-green-400";
}

function relativeTimeLabel(isoDate: string): string {
  const timestamp = new Date(isoDate).getTime();
  const deltaMinutes = Math.max(0, Math.round((Date.now() - timestamp) / 60000));

  if (deltaMinutes < 1) return "just now";
  if (deltaMinutes < 60) return `${deltaMinutes}m ago`;

  const deltaHours = Math.round(deltaMinutes / 60);
  if (deltaHours < 24) return `${deltaHours}h ago`;

  const deltaDays = Math.round(deltaHours / 24);
  return `${deltaDays}d ago`;
}

function formatImpact(card: DecisionCard) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: card.financial_impact.currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(card.financial_impact.estimated_revenue_at_risk || card.financial_impact.estimated_reorder_cost);
}

function compactSummary(card: DecisionCard) {
  const days = card.operational_impact.days_until_stockout;
  const urgency = card.operational_impact.urgency_tier.toLowerCase();
  return `${days}d to stockout • ${urgency} urgency • ${card.recommended_action}`;
}

export function DecisionCardItem({ card, mode, isSelected = false, onSelect }: DecisionCardItemProps) {
  const router = useRouter();
  const confidence = confidenceTone(card.confidence_score);
  const explanationText = card.issue;
  const urgencyTier = card.operational_impact.urgency_tier;
  const isResolved = card.status !== "pending";

  function handleSelect() {
    if (onSelect) {
      onSelect(card.card_id);
      return;
    }

    router.push(`/decisions?card=${encodeURIComponent(card.card_id)}`);
  }

  return (
    <button
      type="button"
      onClick={handleSelect}
      className={cn(
        "w-full rounded-2xl border border-white/10 bg-white/5 text-left transition-colors hover:border-white/20 hover:bg-white/[0.08]",
        "border-l-4 p-4",
        urgencyAccent(urgencyTier),
        isSelected && "border-white/20 bg-white/[0.09] shadow-[0_12px_28px_rgba(0,0,0,0.18)]",
        isResolved && "opacity-60",
        mode === "compact" ? "space-y-3" : "space-y-4 p-5",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-semibold text-white">{card.sku_name}</p>
          {mode === "full" ? <p className="mt-1 text-xs text-gray-500">{card.sku_id}</p> : <p className="mt-1 text-xs text-gray-500">{compactSummary(card)}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", urgencyBadgeClasses(urgencyTier))}>
            {urgencyTier}
          </span>
          <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", statusBadgeClasses(card.status))}>
            {card.status === "pending" ? "Pending" : card.status === "approved" ? "Approved" : "Rejected"}
          </span>
        </div>
      </div>

      <p
        className={cn("text-sm leading-6 text-gray-300", mode === "compact" && "overflow-hidden")}
        style={
          mode === "compact"
            ? {
                display: "-webkit-box",
                WebkitLineClamp: 1,
                WebkitBoxOrient: "vertical",
              }
            : undefined
        }
      >
        {explanationText}
      </p>

      <div className="flex flex-wrap gap-2">
        <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
          <Gauge className="h-3.5 w-3.5" />
          P: {card.priority_score.toFixed(1)}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
          <span className={cn("h-2 w-2 rounded-full", confidence.fill)} />
          C: {card.confidence_score.toFixed(2)}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
          <Clock3 className="h-3.5 w-3.5" />
          {card.operational_impact.days_until_stockout} days
        </span>
        {mode === "full" ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
            <ShieldAlert className="h-3.5 w-3.5" />
            <RiskTierBadge tier={card.operational_impact.supplier_risk_tier} />
          </span>
        ) : null}
        {card.warnings.length > 0 ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/20 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-200">
            <AlertTriangle className="h-3.5 w-3.5" />
            {card.warnings.length}
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="space-y-1">
          <p className="font-medium text-primary">{mode === "compact" ? "Recommended next step" : card.recommended_action}</p>
          <p className="text-gray-400">{formatImpact(card)} at risk</p>
        </div>
        <p className="text-gray-500">{relativeTimeLabel(card.generated_at)}</p>
      </div>
    </button>
  );
}
