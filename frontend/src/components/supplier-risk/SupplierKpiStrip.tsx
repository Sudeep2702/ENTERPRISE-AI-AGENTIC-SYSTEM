"use client";

import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts";

import { RISK_TIER_COLORS } from "@/lib/riskTierColors";

type SupplierKpiStripProps = {
  totalCount: number;
  criticalCount: number;
  elevatedCount: number;
  guardedCount: number;
  lowCount: number;
  loading: boolean;
};

export function SupplierKpiStrip({
  totalCount,
  criticalCount,
  elevatedCount,
  guardedCount,
  lowCount,
  loading,
}: SupplierKpiStripProps) {
  const kpis = [
    { label: "Total Suppliers", value: totalCount, accent: "text-white" },
    { label: "Critical", value: criticalCount, accent: "text-red-400" },
    { label: "Elevated", value: elevatedCount, accent: "text-orange-400" },
    { label: "Guarded", value: guardedCount, accent: "text-yellow-400" },
  ];

  const donutData = [
    { name: "Critical", value: criticalCount, fill: RISK_TIER_COLORS.Critical.hex },
    { name: "Elevated", value: elevatedCount, fill: RISK_TIER_COLORS.Elevated.hex },
    { name: "Guarded", value: guardedCount, fill: RISK_TIER_COLORS.Guarded.hex },
    { name: "Low", value: lowCount, fill: RISK_TIER_COLORS.Low.hex },
  ].filter((item) => item.value > 0);

  return (
    <div className="grid gap-3 lg:grid-cols-[repeat(4,minmax(0,1fr))_300px]">
      {kpis.map((item) => (
        <div key={item.label} className="rounded-xl border border-white/10 bg-white/5 p-4">
          {loading ? (
            <>
              <div className="h-3 w-24 animate-pulse rounded bg-white/10" />
              <div className="mt-4 h-8 w-16 animate-pulse rounded bg-white/10" />
            </>
          ) : (
            <>
              <p className="text-xs uppercase tracking-wide text-gray-500">{item.label}</p>
              <p className={`mt-3 text-3xl font-semibold ${item.accent}`}>{item.value}</p>
            </>
          )}
        </div>
      ))}

      <div className="rounded-xl border border-white/10 bg-white/5 p-4">
        {loading ? (
          <div className="h-[120px] animate-pulse rounded-xl bg-white/10" />
        ) : (
          <div className="flex items-center justify-between gap-4">
            <div className="relative h-[120px] w-[120px] shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={donutData} dataKey="value" innerRadius={36} outerRadius={56} strokeWidth={0}>
                    {donutData.map((entry) => (
                      <Cell key={entry.name} fill={entry.fill} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-2xl font-semibold text-white">{totalCount}</span>
                <span className="text-[11px] uppercase tracking-wide text-gray-500">Suppliers</span>
              </div>
            </div>

            <div className="min-w-[120px] space-y-3 text-sm">
              <div className="flex items-center justify-between gap-3 whitespace-nowrap text-gray-300">
                <span className="h-2.5 w-2.5 rounded-full bg-red-500" />
                <span className="flex-1">Critical</span>
                <span>{criticalCount}</span>
              </div>
              <div className="flex items-center justify-between gap-3 whitespace-nowrap text-gray-300">
                <span className="h-2.5 w-2.5 rounded-full bg-orange-500" />
                <span className="flex-1">Elevated</span>
                <span>{elevatedCount}</span>
              </div>
              <div className="flex items-center justify-between gap-3 whitespace-nowrap text-gray-300">
                <span className="h-2.5 w-2.5 rounded-full bg-yellow-400" />
                <span className="flex-1">Guarded</span>
                <span>{guardedCount}</span>
              </div>
              <div className="flex items-center justify-between gap-3 whitespace-nowrap text-gray-300">
                <span className="h-2.5 w-2.5 rounded-full bg-green-500" />
                <span className="flex-1">Low</span>
                <span>{lowCount}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
