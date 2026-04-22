"use client";

import { useMemo, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { getRiskTierColor } from "@/lib/riskTierColors";

type RiskTrendSparklineProps = {
  supplierId: string;
  tier: string;
  finalScore: number;
};

type TrendPoint = {
  date: string;
  score: number;
  shortDate: string;
};

function deterministicOffset(seed: string): number {
  let hash = 0;
  for (let index = 0; index < seed.length; index += 1) {
    hash = (hash * 31 + seed.charCodeAt(index)) % 9973;
  }
  return hash;
}

function buildTrendData(supplierId: string, finalScore: number, days: 7 | 30): TrendPoint[] {
  const today = new Date();
  const scores = new Array<number>(days).fill(0);
  scores[days - 1] = Math.max(0, Math.min(finalScore, 100));

  // Walk backward from the known final score so the line always ends on the live risk score.
  for (let index = days - 2; index >= 0; index -= 1) {
    const offset = (deterministicOffset(`${supplierId}-${index}`) % 8) - 4;
    scores[index] = Math.max(0, Math.min(scores[index + 1] + offset, 100));
  }

  return scores.map((score, index) => {
    const pointDate = new Date(today);
    pointDate.setDate(today.getDate() - ((days - 1) - index));

    return {
      date: pointDate.toISOString().slice(0, 10),
      score: Math.round(score * 10) / 10,
      shortDate: pointDate.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    };
  });
}

function TrendTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }

  return (
    <div className="rounded-lg border border-white/10 bg-gray-900 px-3 py-2 text-xs text-white shadow-xl">
      <p className="text-gray-400">{label}</p>
      <p className="mt-1 font-medium">{payload[0].value.toFixed(1)} / 100</p>
    </div>
  );
}

export function RiskTrendSparkline({ supplierId, tier, finalScore }: RiskTrendSparklineProps) {
  const [windowSize, setWindowSize] = useState<7 | 30>(7);
  const color = getRiskTierColor(tier);

  const data = useMemo(() => buildTrendData(supplierId, finalScore, windowSize), [finalScore, supplierId, windowSize]);

  return (
    <div className="space-y-4 rounded-xl border border-white/10 bg-white/5 p-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="font-semibold text-white">Risk Score Trend</p>
          <p className="text-sm text-gray-400">Deterministic trend anchored to the current score.</p>
        </div>
        <div className="flex items-center gap-2">
          {[7, 30].map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setWindowSize(value as 7 | 30)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                windowSize === value
                  ? "border-white/20 bg-white/10 text-white"
                  : "border-white/10 text-gray-400 hover:bg-white/5"
              }`}
            >
              {value}D
            </button>
          ))}
        </div>
      </div>

      <div className="h-[100px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <XAxis dataKey="shortDate" tickLine={false} axisLine={false} tickMargin={8} minTickGap={24} />
            <YAxis hide domain={[0, 100]} />
            <Tooltip content={<TrendTooltip />} />
            <Line type="monotone" dataKey="score" stroke={color.hex} strokeWidth={2.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
