import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type ProjectionRecommendation = {
  current_inventory: number;
  average_daily_demand: number;
  reorder_point: number;
  safety_stock_adjusted: number;
};

type ProjectionPoint = {
  date: string;
  stock: number;
  reorderPoint: number;
  safetyStock: number;
};

type InventoryProjectionChartProps = {
  recommendation: ProjectionRecommendation | null;
};

function buildProjectionData(rec: ProjectionRecommendation): ProjectionPoint[] {
  const points: ProjectionPoint[] = [];
  let stock = rec.current_inventory;
  const daily = rec.average_daily_demand;
  const today = new Date();

  for (let i = 0; i <= 60; i += 1) {
    const date = new Date(today);
    date.setDate(today.getDate() + i);
    points.push({
      date: date.toISOString().slice(0, 10),
      stock: Math.max(0, Math.round(stock)),
      reorderPoint: Math.round(rec.reorder_point),
      safetyStock: Math.round(rec.safety_stock_adjusted),
    });
    stock -= daily;
  }

  return points;
}

function ProjectionTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ name: string; value: number; color: string }>;
  label?: string;
}) {
  if (!active || !payload || payload.length === 0 || !label) {
    return null;
  }

  const dateLabel = new Date(label).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });

  return (
    <div className="rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm text-white shadow-xl">
      <p className="mb-2 text-xs text-gray-400">{dateLabel}</p>
      {payload.map((item) => (
        <div key={item.name} className="flex items-center justify-between gap-4">
          <span className="text-gray-300">{item.name}</span>
          <span style={{ color: item.color }}>{item.value.toLocaleString()}</span>
        </div>
      ))}
    </div>
  );
}

export function InventoryProjectionChart({ recommendation }: InventoryProjectionChartProps) {
  if (!recommendation) {
    return (
      <div className="rounded-xl border border-dashed border-white/10 bg-white/5 p-6 text-sm text-gray-400">
        Projection data will appear when a SKU recommendation is selected.
      </div>
    );
  }

  const data = buildProjectionData(recommendation);
  const zeroCrossingIndex = data.findIndex((point, index) => point.stock === 0 && index > 0 && data[index - 1].stock > 0);
  const zeroCrossingDate = zeroCrossingIndex >= 0 ? data[zeroCrossingIndex].date : null;
  const lastDate = data[data.length - 1]?.date;

  return (
    <div className="space-y-4 rounded-xl border border-white/10 bg-background/70 p-4">
      <div>
        <p className="font-semibold text-white">Inventory projection (60 days)</p>
        <p className="text-sm text-gray-400">Projected depletion against reorder point and safety stock thresholds.</p>
      </div>

      <div className="h-[200px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" vertical={false} />
            <XAxis
              dataKey="date"
              tickLine={false}
              axisLine={false}
              minTickGap={32}
              tickFormatter={(value) =>
                new Date(value).toLocaleDateString("en-US", {
                  month: "short",
                  day: "numeric",
                })
              }
              interval={9}
            />
            <YAxis tickLine={false} axisLine={false} tickMargin={8} />
            <Tooltip content={<ProjectionTooltip />} />
            {zeroCrossingDate && lastDate ? (
              <ReferenceArea x1={zeroCrossingDate} x2={lastDate} fill="#ef4444" fillOpacity={0.08} />
            ) : null}
            <Line type="monotone" dataKey="stock" name="Projected stock" stroke="#3b82f6" strokeWidth={2} dot={false} />
            <Line
              type="monotone"
              dataKey="reorderPoint"
              name="Reorder point"
              stroke="#f59e0b"
              strokeDasharray="4 2"
              strokeWidth={1.5}
              dot={false}
            />
            <Line
              type="monotone"
              dataKey="safetyStock"
              name="Safety stock"
              stroke="#ef4444"
              strokeDasharray="2 2"
              strokeWidth={1}
              dot={false}
            />
            <Legend
              verticalAlign="bottom"
              align="left"
              wrapperStyle={{ color: "#d1d5db", fontSize: "12px", paddingTop: "8px" }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
