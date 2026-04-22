import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

type StatCardProps = {
  title: string;
  value: string;
  delta: string;
  trend: "up" | "down";
  description: string;
  icon: LucideIcon;
};

export function StatCard({ title, value, delta, trend, description, icon: Icon }: StatCardProps) {
  const TrendIcon = trend === "up" ? ArrowUpRight : ArrowDownRight;

  return (
    <Card className="rounded-xl">
      <CardHeader className="flex flex-row items-start justify-between space-y-0 p-6">
        <div className="space-y-2">
          <p className="text-sm font-medium text-muted-foreground">{title}</p>
          <CardTitle className="text-3xl font-semibold tracking-tight">{value}</CardTitle>
        </div>
        <div className="rounded-lg border bg-secondary/70 p-2 text-muted-foreground">
          <Icon className="h-5 w-5" />
        </div>
      </CardHeader>
      <CardContent className="flex items-center justify-between p-6 pt-0">
        <div className="flex items-center gap-2 text-sm font-medium">
          <TrendIcon
            className={cn(
              "h-4 w-4",
              trend === "up" ? "text-emerald-400" : "text-rose-400",
            )}
          />
          <span
            className={cn(
              trend === "up" ? "text-emerald-400" : "text-rose-400",
            )}
          >
            {delta}
          </span>
        </div>
        <p className="text-xs text-muted-foreground">{description}</p>
      </CardContent>
    </Card>
  );
}
