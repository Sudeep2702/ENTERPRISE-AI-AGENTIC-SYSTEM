"use client";

import { cn } from "@/lib/utils";

type ConfidenceBarProps = {
  value: number;
};

export function confidenceTone(value: number) {
  if (value >= 0.75) {
    return {
      fill: "bg-green-500",
      text: "text-green-400",
      label: "High confidence - strong signal agreement",
    };
  }

  if (value >= 0.45) {
    return {
      fill: "bg-amber-400",
      text: "text-amber-300",
      label: "Medium confidence - mixed or partial signals",
    };
  }

  return {
    fill: "bg-red-500",
    text: "text-red-400",
    label: "Low confidence - limited or conflicting data",
  };
}

export function ConfidenceBar({ value }: ConfidenceBarProps) {
  const tone = confidenceTone(value);
  const percentage = Math.max(0, Math.min(value * 100, 100));

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-3">
        <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-white/10">
          <div className={cn("h-full rounded-full transition-[width]", tone.fill)} style={{ width: `${percentage}%` }} />
        </div>
        <span className={cn("min-w-12 text-right text-sm font-medium", tone.text)}>{value.toFixed(2)}</span>
      </div>
      <p className="text-xs text-gray-400">{tone.label}</p>
    </div>
  );
}
