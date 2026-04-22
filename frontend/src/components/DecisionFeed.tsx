"use client";

import Link from "next/link";
import { ArrowRight, Check, Clock3, RefreshCcw, X } from "lucide-react";

import type { DecisionCard } from "@/hooks/useDecisions";
import { RiskTierBadge } from "@/lib/riskTierColors";
import { cn } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type DecisionFeedProps = {
  decisions: DecisionCard[];
  loading: boolean;
  error: string | null;
  inFlightCardIds: Set<string>;
  cardErrors: Record<string, string | undefined>;
  onApprove: (cardId: string) => Promise<void>;
  onReject: (cardId: string) => Promise<void>;
};

function urgencyBadgeClasses(urgency: string) {
  if (urgency === "Critical") {
    return "border-red-500/30 bg-red-500/20 text-red-400";
  }
  if (urgency === "High") {
    return "border-amber-500/30 bg-amber-500/20 text-amber-400";
  }
  if (urgency === "Guarded" || urgency === "Medium") {
    return "border-blue-500/30 bg-blue-500/20 text-blue-400";
  }
  return "border-green-500/30 bg-green-500/20 text-green-400";
}

function statusBadgeClasses(status: "approved" | "rejected") {
  if (status === "approved") {
    return "border border-green-500/30 bg-green-500/20 text-green-400";
  }

  return "border border-red-500/30 bg-red-500/20 text-red-400";
}

function relativeTimeLabel(isoDate: string) {
  const timestamp = new Date(isoDate).getTime();
  const deltaMinutes = Math.max(0, Math.round((Date.now() - timestamp) / 60000));

  if (deltaMinutes < 1) return "just now";
  if (deltaMinutes < 60) return `${deltaMinutes} min ago`;

  const deltaHours = Math.round(deltaMinutes / 60);
  if (deltaHours < 24) return `${deltaHours} hr ago`;

  const deltaDays = Math.round(deltaHours / 24);
  return `${deltaDays} day${deltaDays === 1 ? "" : "s"} ago`;
}

function formatMoney(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
}

function confidenceDot(score: number) {
  if (score >= 0.75) return "bg-green-400";
  if (score >= 0.45) return "bg-amber-400";
  return "bg-red-400";
}

export function DecisionFeed({
  decisions,
  loading,
  error,
  inFlightCardIds,
  cardErrors,
  onApprove,
  onReject,
}: DecisionFeedProps) {
  const cards = [...decisions]
    .sort((left, right) => new Date(right.generated_at).getTime() - new Date(left.generated_at).getTime())
    .slice(0, 3);

  return (
    <Card className="rounded-xl">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="space-y-1">
          <CardTitle>Latest AI decisions</CardTitle>
          <CardDescription>Approve or reject live orchestrator recommendations without leaving the dashboard.</CardDescription>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <RefreshCcw className="h-3.5 w-3.5" />
          <span>Auto-refreshes every 60s</span>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="h-44 animate-pulse rounded-xl bg-white/10" />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
            {error}
          </div>
        ) : cards.length === 0 ? (
          <div className="rounded-xl border border-white/10 bg-white/5 p-5 text-sm text-gray-400">
            No active decision cards. Supply chain is healthy.
          </div>
        ) : (
          <>
            <div className="space-y-3">
              {cards.map((card) => {
                const isInFlight = inFlightCardIds.has(card.card_id);
                const currentError = cardErrors[card.card_id];
                const isPending = card.status === "pending" || isInFlight;

                return (
                  <div
                    key={card.card_id}
                    className={cn(
                      "rounded-xl border border-white/10 bg-white/5 p-5 transition-colors",
                      card.status !== "pending" && "bg-zinc-800/50",
                    )}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-base font-semibold text-white">{card.sku_name}</p>
                        <p
                          className="mt-2 overflow-hidden text-sm leading-6 text-gray-300"
                          style={{
                            display: "-webkit-box",
                            WebkitLineClamp: 2,
                            WebkitBoxOrient: "vertical",
                          }}
                        >
                          {card.issue}
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", urgencyBadgeClasses(card.operational_impact.urgency_tier))}>
                          {card.operational_impact.urgency_tier}
                        </span>
                        {card.status !== "pending" ? (
                          <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium", statusBadgeClasses(card.status))}>
                            {card.status === "approved" ? <Check className="h-4 w-4" /> : <X className="h-4 w-4" />}
                            {card.status === "approved" ? "Approved" : "Rejected"}
                          </span>
                        ) : null}
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2">
                      <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
                        P: {card.priority_score.toFixed(1)}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
                        <span className={cn("h-2 w-2 rounded-full", confidenceDot(card.confidence_score))} />
                        C: {card.confidence_score.toFixed(2)}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
                        <Clock3 className="h-3.5 w-3.5" />
                        {card.operational_impact.days_until_stockout} days
                      </span>
                      <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-300">
                        <span>Supplier risk</span>
                        <RiskTierBadge tier={card.operational_impact.supplier_risk_tier} size="sm" />
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                      <div className="space-y-1">
                        <p className="font-medium text-primary">{card.recommended_action}</p>
                        <p className="text-gray-400">{formatMoney(card.financial_impact.estimated_revenue_at_risk || card.financial_impact.estimated_reorder_cost)} at risk</p>
                      </div>
                      <p className="text-gray-500">{relativeTimeLabel(card.generated_at)}</p>
                    </div>

                    <div className="mt-5">
                      {card.status === "approved" ? (
                        <span className={cn("inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium", statusBadgeClasses("approved"))}>
                          <Check className="h-4 w-4" />
                          Approved
                        </span>
                      ) : card.status === "rejected" ? (
                        <span className={cn("inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium", statusBadgeClasses("rejected"))}>
                          <X className="h-4 w-4" />
                          Rejected
                        </span>
                      ) : (
                        <div className="flex flex-wrap gap-3">
                          <button
                            type="button"
                            disabled={isInFlight}
                            onClick={() => void onApprove(card.card_id)}
                            className="inline-flex min-w-[180px] items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-70"
                          >
                            {isInFlight ? <RefreshCcw className="h-4 w-4 animate-spin" /> : null}
                            Approve - {formatMoney(card.financial_impact.estimated_reorder_cost)}
                          </button>
                          <button
                            type="button"
                            disabled={isInFlight}
                            onClick={() => void onReject(card.card_id)}
                            className="inline-flex min-w-[120px] items-center justify-center gap-2 rounded-lg border border-white/20 px-4 py-2.5 text-sm font-medium text-gray-300 transition-colors hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-70"
                          >
                            {isInFlight ? <RefreshCcw className="h-4 w-4 animate-spin" /> : null}
                            Reject
                          </button>
                        </div>
                      )}
                      {currentError ? <p className="mt-3 text-sm text-red-300">{currentError}</p> : null}
                    </div>
                  </div>
                );
              })}
            </div>
            <Link
              href="/decisions"
              className="inline-flex items-center gap-2 text-sm font-medium text-primary transition-colors hover:text-primary/80"
            >
              View all {decisions.length} decisions
              <ArrowRight className="h-4 w-4" />
            </Link>
          </>
        )}
      </CardContent>
    </Card>
  );
}
