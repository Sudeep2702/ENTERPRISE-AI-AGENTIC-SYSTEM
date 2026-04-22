"use client";

import { AlertTriangle, Gauge, LineChart, Target } from "lucide-react";

import { RiskTierBadge } from "@/lib/riskTierColors";

type EvidenceChipsProps = {
  demandTrend: string;
  supplierRiskTier: string;
  forecastConfidence: number;
  warningsCount: number;
};

function demandTrendLabel(trend: string) {
  if (trend === "rising") return "Rising Demand";
  if (trend === "falling") return "Falling Demand";
  return "Stable Demand";
}

export function EvidenceChips({
  demandTrend,
  supplierRiskTier,
  forecastConfidence,
  warningsCount,
}: EvidenceChipsProps) {
  return (
    <div className="flex flex-wrap gap-2">
      <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-gray-300">
        <LineChart className="h-3.5 w-3.5" />
        {demandTrendLabel(demandTrend)}
      </span>
      <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-gray-300">
        <Gauge className="h-3.5 w-3.5" />
        <RiskTierBadge tier={supplierRiskTier} />
      </span>
      <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-gray-300">
        <Target className="h-3.5 w-3.5" />
        Forecast: {Math.round(forecastConfidence * 100)}%
      </span>
      {warningsCount > 0 ? (
        <span className="inline-flex items-center gap-2 rounded-full border border-amber-500/20 bg-amber-500/10 px-3 py-1 text-xs text-amber-200">
          <AlertTriangle className="h-3.5 w-3.5" />
          {warningsCount} Data Warnings
        </span>
      ) : null}
    </div>
  );
}
