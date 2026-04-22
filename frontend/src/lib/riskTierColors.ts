import * as React from "react";

import { cn } from "@/lib/utils";

const RISK_TIER_COLOR_DEFAULT = {
  bg: "bg-zinc-400",
  text: "text-zinc-400",
  hex: "#a1a1aa",
};

export const RISK_TIER_COLORS = {
  Critical: { bg: "bg-red-500", text: "text-red-500", hex: "#ef4444" },
  Elevated: { bg: "bg-orange-500", text: "text-orange-500", hex: "#f97316" },
  Guarded: { bg: "bg-yellow-400", text: "text-yellow-400", hex: "#facc15" },
  Low: { bg: "bg-green-500", text: "text-green-500", hex: "#22c55e" },
  default: RISK_TIER_COLOR_DEFAULT,
} as const;

export function getRiskTierColor(tier: string) {
  if (tier in RISK_TIER_COLORS) {
    return RISK_TIER_COLORS[tier as keyof Omit<typeof RISK_TIER_COLORS, "default">];
  }

  return RISK_TIER_COLORS.default;
}

type RiskTierBadgeProps = {
  tier: string;
  size?: "sm" | "md";
};

export function RiskTierBadge({ tier, size = "sm" }: RiskTierBadgeProps) {
  const color = getRiskTierColor(tier);

  return React.createElement(
    "span",
    {
      className: cn(
        "inline-flex items-center rounded-full font-medium text-white",
        color.bg,
        size === "sm" ? "px-2 py-0.5 text-xs" : "px-3 py-1 text-sm",
      ),
    },
    tier,
  );
}
