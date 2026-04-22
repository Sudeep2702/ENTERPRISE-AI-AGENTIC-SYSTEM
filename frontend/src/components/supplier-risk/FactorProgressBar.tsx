"use client";

import { getRiskTierColor } from "@/lib/riskTierColors";
import { cn } from "@/lib/utils";

type FactorProgressBarProps = {
  factorName: string;
  score: number;
  tier: string;
  contribution: number;
};

export function FactorProgressBar({ factorName, score, tier, contribution }: FactorProgressBarProps) {
  const color = getRiskTierColor(tier);

  return (
    <div className="space-y-2 rounded-xl border border-white/10 bg-white/5 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-white">{factorName}</p>
        <span className="text-sm text-gray-300">{score.toFixed(1)} / 100</span>
      </div>
      <div className="h-2.5 overflow-hidden rounded-full bg-white/10">
        <div className={cn("h-full rounded-full", color.bg)} style={{ width: `${Math.max(0, Math.min(score, 100))}%` }} />
      </div>
      <p className="text-xs text-gray-400">Contributes {contribution.toFixed(1)} pts to final score</p>
    </div>
  );
}
