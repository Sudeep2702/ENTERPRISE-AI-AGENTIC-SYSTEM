"use client";

import * as React from "react";

import { CardDescription } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export type ChartConfig = Record<
  string,
  {
    label: string;
    color: string;
  }
>;

export function ChartContainer({
  config,
  className,
  children,
}: {
  config: ChartConfig;
  className?: string;
  children: React.ReactNode;
}) {
  const style = React.useMemo(
    () =>
      Object.fromEntries(
        Object.entries(config).map(([key, value]) => [`--color-${key}`, value.color]),
      ) as React.CSSProperties,
    [config],
  );

  return (
    <div className={cn("h-[320px] w-full", className)} style={style}>
      {children}
    </div>
  );
}

export function ChartTooltipContent({
  active,
  payload,
  label,
  valueFormatter,
}: {
  active?: boolean;
  payload?: Array<{
    dataKey?: string | number;
    name?: string;
    value?: number | string;
    color?: string;
  }>;
  label?: string | number;
  valueFormatter?: (value: number) => string;
}) {
  if (!active || !payload?.length) {
    return null;
  }

  return (
    <div className="rounded-lg border bg-popover px-3 py-2 shadow-sm">
      <p className="mb-2 text-xs font-semibold text-foreground">{label}</p>
      <div className="space-y-1">
        {payload.map((item) => (
          <div key={item.dataKey?.toString()} className="flex items-center justify-between gap-4 text-xs">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: item.color }} />
              <CardDescription className="text-xs text-foreground">{item.name}</CardDescription>
            </div>
            <span className="font-semibold text-foreground">
              {valueFormatter && typeof item.value === "number" ? valueFormatter(item.value) : item.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
