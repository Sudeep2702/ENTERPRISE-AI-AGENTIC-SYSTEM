"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, ChevronRight } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

type SupplierRiskTier = "Low" | "Guarded" | "Elevated" | "High" | "Critical";

type SupplierRiskItem = {
  supplier_id: string;
  supplier_name: string;
  final_score: number;
  risk_tier: SupplierRiskTier;
};

type SupplierRiskResponse = {
  suppliers: SupplierRiskItem[];
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const MAX_VISIBLE_ROWS = 8;

function riskTierLabel(tier: SupplierRiskTier): "Critical" | "High" {
  return tier === "Critical" ? "Critical" : "High";
}

function riskBadgeClasses(tier: SupplierRiskTier): string {
  if (tier === "Critical") {
    return "border-red-500/30 bg-red-500/20 text-red-400";
  }
  return "border-amber-500/30 bg-amber-500/20 text-amber-400";
}

function rowAccentClasses(tier: SupplierRiskTier): string {
  if (tier === "Critical") {
    return "border-l-red-500/60";
  }
  return "border-l-amber-500/60";
}

export function RiskEventsList() {
  const [suppliers, setSuppliers] = useState<SupplierRiskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function loadRiskEvents() {
      setLoading(true);
      setError(null);

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/supplier-risk`, {
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Active risk events could not be loaded.");
        }

        const payload = (await response.json()) as SupplierRiskResponse;
        setSuppliers(payload.suppliers);
      } catch (caughtError) {
        if (controller.signal.aborted) {
          return;
        }
        const message = caughtError instanceof Error ? caughtError.message : "Active risk events could not be loaded.";
        setError(message);
        setSuppliers([]);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void loadRiskEvents();
    return () => controller.abort();
  }, []);

  const atRiskSuppliers = useMemo(() => {
    return suppliers
      .filter((supplier) => supplier.risk_tier === "Critical" || supplier.risk_tier === "High")
      .sort((left, right) => {
        const leftPriority = left.risk_tier === "Critical" ? 0 : 1;
        const rightPriority = right.risk_tier === "Critical" ? 0 : 1;
        if (leftPriority !== rightPriority) {
          return leftPriority - rightPriority;
        }
        return right.final_score - left.final_score;
      });
  }, [suppliers]);

  const visibleSuppliers = expanded ? atRiskSuppliers : atRiskSuppliers.slice(0, MAX_VISIBLE_ROWS);
  const hiddenCount = Math.max(0, atRiskSuppliers.length - MAX_VISIBLE_ROWS);

  return (
    <Card className="rounded-xl">
      <CardHeader>
        <CardTitle>Active risk events</CardTitle>
        <CardDescription>Suppliers currently flagged above normal operating tolerance.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <div key={index} className="h-20 animate-pulse rounded-xl bg-white/10" />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">{error}</div>
        ) : atRiskSuppliers.length === 0 ? (
          <div className="flex items-center gap-3 rounded-xl border border-green-500/30 bg-green-500/10 p-4 text-green-300">
            <CheckCircle2 className="h-5 w-5" />
            <div>
              <p className="font-medium">All suppliers healthy</p>
              <p className="text-sm text-green-200/80">No High or Critical supplier events are active right now.</p>
            </div>
          </div>
        ) : (
          <>
            {visibleSuppliers.map((supplier) => (
              <div
                key={supplier.supplier_id}
                className={cn(
                  "rounded-xl border border-white/10 bg-white/5 p-4 transition-colors hover:border-white/20",
                  "border-l-4",
                  rowAccentClasses(supplier.risk_tier),
                )}
              >
                <div className="flex items-start gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-white">{supplier.supplier_name}</p>
                        <p className="mt-1 text-xs text-gray-400">{supplier.supplier_id}</p>
                      </div>
                      <Badge variant="outline" className={riskBadgeClasses(supplier.risk_tier)}>
                        {riskTierLabel(supplier.risk_tier)}
                      </Badge>
                    </div>
                    <div className="mt-3">
                      <div className="h-2 overflow-hidden rounded-full bg-white/10">
                        <div
                          className={cn(
                            "h-full rounded-full",
                            supplier.risk_tier === "Critical" ? "bg-red-400" : "bg-amber-400",
                          )}
                          style={{ width: `${Math.max(0, Math.min(100, supplier.final_score))}%` }}
                        />
                      </div>
                      <div className="mt-2 flex items-center gap-2 text-xs text-gray-400">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        <span>Risk score {supplier.final_score.toFixed(1)}</span>
                      </div>
                    </div>
                  </div>
                  <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-gray-500" />
                </div>
              </div>
            ))}
            {!expanded && hiddenCount > 0 ? (
              <button
                type="button"
                onClick={() => setExpanded(true)}
                className="w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-sm font-medium text-gray-300 transition-colors hover:border-white/20 hover:bg-white/10"
              >
                Show {hiddenCount} more
              </button>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
