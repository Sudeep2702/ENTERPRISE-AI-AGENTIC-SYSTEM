type InventoryStatsItem = {
  urgency_tier: string;
  estimated_reorder_cost: number;
  days_until_stockout: number;
};

type InventoryStatsBarProps = {
  items: InventoryStatsItem[];
  loading: boolean;
};

function formatCurrencyCompact(value: number) {
  if (value >= 1_000_000) {
    return `$${(value / 1_000_000).toFixed(1)}M`;
  }

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value);
}

export function InventoryStatsBar({ items, loading }: InventoryStatsBarProps) {
  if (loading) {
    return (
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="rounded-lg bg-gray-800 p-3">
            <div className="h-3 w-20 animate-pulse rounded bg-white/10" />
            <div className="mt-3 h-8 w-24 animate-pulse rounded bg-white/10" />
          </div>
        ))}
      </div>
    );
  }

  const criticalCount = items.filter((item) => item.urgency_tier === "Critical").length;
  const highCount = items.filter((item) => item.urgency_tier === "High").length;
  const reorderCost = items
    .filter((item) => item.urgency_tier === "Critical" || item.urgency_tier === "High")
    .reduce((sum, item) => sum + item.estimated_reorder_cost, 0);
  const averageDaysValues = items
    .map((item) => item.days_until_stockout)
    .filter((days) => days > 0);
  const averageDays =
    averageDaysValues.length === 0
      ? 0
      : Math.round(averageDaysValues.reduce((sum, days) => sum + days, 0) / averageDaysValues.length);

  const cards = [
    { label: "Critical SKUs", value: criticalCount.toString(), valueClassName: "text-red-400" },
    { label: "At Risk SKUs", value: highCount.toString(), valueClassName: "text-amber-400" },
    { label: "Total Reorder Cost", value: formatCurrencyCompact(reorderCost), valueClassName: "text-white" },
    { label: "Avg Days To Stockout", value: `${averageDays} days`, valueClassName: "text-white" },
  ];

  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => (
        <div key={card.label} className="rounded-lg bg-gray-800 p-3">
          <p className="text-xs uppercase tracking-wide text-gray-500">{card.label}</p>
          <p className={`mt-2 text-2xl font-medium ${card.valueClassName}`}>{card.value}</p>
        </div>
      ))}
    </div>
  );
}
