"use client";

import { useEffect, useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, ArrowUpDown, Loader2, Search, TriangleAlert, X } from "lucide-react";

import { InventoryProjectionChart } from "@/components/InventoryProjectionChart";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer, ChartTooltipContent } from "@/components/ui/chart";
import { buildDecisionCardId, useDecisions } from "@/hooks/useDecisions";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, formatCost, formatCostShort, LoadingSkeleton, PageHeader, StatCard, UrgencyBadge } from "@/lib/ux";
import { cn } from "@/lib/utils";

type ForecastPoint = {
  date: string;
  predicted_units: number;
  lower_bound: number;
  upper_bound: number;
};

type ForecastResponse = {
  sku_id: string;
  generated_at: string;
  average_daily_demand: number;
  trend_direction: "rising" | "stable" | "falling";
  confidence_score: number;
  seasonality_applied: boolean;
  risk_event_adjustment: number;
  risk_event_id: string | null;
  horizon_7: ForecastPoint[];
  horizon_30: ForecastPoint[];
  horizon_90: ForecastPoint[];
  data_warning?: string | null;
};

type ForecastHorizon = "7" | "30" | "90";
type UrgencyTier = "Critical" | "High" | "Medium" | "Guarded" | "Low" | "Overstock";
type SupplierRiskTier = "Low" | "Guarded" | "High" | "Elevated" | "Critical";

type AlternateSupplier = {
  supplier_id: string | null;
  supplier_name: string | null;
  risk_tier: string | null;
  note: string | null;
} | null;

type InventoryRecommendation = {
  sku_id: string;
  sku_name: string;
  category: string;
  warehouse_region: string;
  generated_at: string;
  average_daily_demand: number;
  demand_std_dev: number | null;
  safety_stock_raw: number;
  safety_stock_adjusted: number;
  safety_stock_method: string;
  service_level_z: number;
  lead_time_days_raw: number;
  lead_time_days_adjusted: number;
  reorder_point: number;
  reorder_quantity: number;
  ordering_cost_used: number;
  holding_cost_per_unit: number;
  current_inventory: number;
  projected_stockout_date: string | null;
  days_until_stockout: number;
  stockout_method: string;
  urgency_tier: UrgencyTier;
  unit_cost: number;
  estimated_reorder_cost: number;
  primary_supplier_id: string;
  primary_supplier_name: string;
  primary_supplier_risk_tier: SupplierRiskTier;
  supplier_risk_modifier: number;
  alternate_supplier: AlternateSupplier;
  explanation: string;
  data_warnings: string[];
};

type InventoryRecommendationListResponse = {
  recommendations: InventoryRecommendation[];
  generated_at: string;
  total_skus: number;
  critical_count: number;
  high_count: number;
  overstock_count: number;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const HORIZON_LABELS: Record<ForecastHorizon, string> = { "7": "7D", "30": "30D", "90": "90D" };
const URGENCY_OPTIONS: Array<"All" | UrgencyTier> = ["All", "Critical", "High", "Medium", "Guarded", "Low", "Overstock"];

function SortableHead({ label }: { label: string }) {
  return (
    <button type="button" className="inline-flex items-center gap-2 text-left font-semibold text-muted-foreground">
      <span>{label}</span>
      <ArrowUpDown className="h-3.5 w-3.5" />
    </button>
  );
}

function StatTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-muted/40 p-4">
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-1 font-semibold">{value}</p>
    </div>
  );
}

function trendBadgeClasses(trend: ForecastResponse["trend_direction"]) {
  if (trend === "rising") return "border-red-500/30 bg-red-500/10 text-red-300";
  if (trend === "falling") return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
  return "border-border bg-muted text-muted-foreground";
}

function formatSafetyStockMethod(method: string) {
  return method === "statistical" ? "Statistical" : "Simple fallback";
}

function urgencyAccentClasses(urgency: UrgencyTier) {
  if (urgency === "Critical") return "border-l-red-500";
  if (urgency === "High" || urgency === "Medium") return "border-l-amber-500";
  if (urgency === "Guarded") return "border-l-blue-500";
  return "border-l-green-500";
}

function stockFillClasses(urgency: UrgencyTier) {
  if (urgency === "Critical") return "bg-red-500";
  if (urgency === "High" || urgency === "Medium") return "bg-amber-500";
  if (urgency === "Guarded") return "bg-blue-500";
  return "bg-green-500";
}

function daysChipClasses(daysUntilStockout: number) {
  if (daysUntilStockout === 0 || daysUntilStockout <= 7) {
    return "border border-red-500/30 bg-red-500/20 text-red-300";
  }

  if (daysUntilStockout <= 30) {
    return "border border-amber-500/30 bg-amber-500/20 text-amber-300";
  }

  return "border border-green-500/30 bg-green-500/20 text-green-300";
}

function isSupplierRiskElevated(tier: SupplierRiskTier) {
  return tier === "Critical" || tier === "High" || tier === "Elevated";
}

function normalizeUrgencyTier(tier: string): string {
  if (tier === "Elevated" || tier === "Medium") {
    return "High";
  }
  if (tier === "Overstock") {
    return "Low";
  }
  return tier;
}

function sectionHeadingClasses() {
  return "mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500";
}

function forecastSeries(response: ForecastResponse | null, horizon: ForecastHorizon) {
  if (!response) return [];
  const key = horizon === "7" ? "horizon_7" : horizon === "30" ? "horizon_30" : "horizon_90";
  return response[key].map((point) => ({
    ...point,
    confidence_span: point.upper_bound - point.lower_bound,
    shortDate: new Date(point.date).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
  }));
}

export default function InventoryPage() {
  const { decisions, approveCard } = useDecisions();
  const [searchTerm, setSearchTerm] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All Categories");
  const [warehouseFilter, setWarehouseFilter] = useState("All Warehouses");
  const [urgencyFilter, setUrgencyFilter] = useState<"All" | UrgencyTier>("All");
  const [selectedSkuId, setSelectedSkuId] = useState("");
  const [activeHorizon, setActiveHorizon] = useState<ForecastHorizon>("30");
  const [listData, setListData] = useState<InventoryRecommendationListResponse | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [isListLoading, setIsListLoading] = useState(true);
  const [recommendation, setRecommendation] = useState<InventoryRecommendation | null>(null);
  const [recommendationError, setRecommendationError] = useState<string | null>(null);
  const [isRecommendationLoading, setIsRecommendationLoading] = useState(true);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [forecastError, setForecastError] = useState<string | null>(null);
  const [isForecastLoading, setIsForecastLoading] = useState(true);
  const [isApprovalLoading, setIsApprovalLoading] = useState(false);
  const [approvalError, setApprovalError] = useState<string | null>(null);
  const [isReorderApproved, setIsReorderApproved] = useState(false);
  const [persistedDecisionStatus, setPersistedDecisionStatus] = useState<"pending" | "approved" | "rejected" | null>(null);
  const [alternateNotice, setAlternateNotice] = useState<string | null>(null);
  const [showWarnings, setShowWarnings] = useState(false);
  const [showForecastSection, setShowForecastSection] = useState(false);
  const [showProjectionSection, setShowProjectionSection] = useState(false);

  const availableCategories = useMemo(() => {
    const categories = new Set<string>(["All Categories"]);
    listData?.recommendations.forEach((item) => categories.add(item.category));
    return Array.from(categories);
  }, [listData]);

  const availableWarehouses = useMemo(() => {
    const warehouses = new Set<string>(["All Warehouses"]);
    listData?.recommendations.forEach((item) => warehouses.add(item.warehouse_region));
    return Array.from(warehouses);
  }, [listData]);

  const filteredRecommendations = useMemo(() => {
    if (!listData) return [];
    const normalizedSearch = searchTerm.trim().toLowerCase();
    return listData.recommendations.filter((item) => {
      const matchesSearch =
        normalizedSearch.length === 0 ||
        item.sku_id.toLowerCase().includes(normalizedSearch) ||
        item.sku_name.toLowerCase().includes(normalizedSearch) ||
        item.primary_supplier_name.toLowerCase().includes(normalizedSearch);
      const matchesCategory = categoryFilter === "All Categories" || item.category === categoryFilter;
      const matchesWarehouse = warehouseFilter === "All Warehouses" || item.warehouse_region === warehouseFilter;
      const matchesUrgency = urgencyFilter === "All" || item.urgency_tier === urgencyFilter;
      return matchesSearch && matchesCategory && matchesWarehouse && matchesUrgency;
    });
  }, [categoryFilter, listData, searchTerm, urgencyFilter, warehouseFilter]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadRecommendations() {
      setIsListLoading(true);
      setListError(null);

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/inventory/recommendations`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error("Inventory recommendations could not be loaded.");
        }

        const payload = (await response.json()) as InventoryRecommendationListResponse;
        setListData(payload);
      } catch (error) {
        if (controller.signal.aborted) return;
        const message = error instanceof Error ? error.message : "Inventory recommendations could not be loaded.";
        setListData(null);
        setListError(message);
      } finally {
        if (!controller.signal.aborted) {
          setIsListLoading(false);
        }
      }
    }

    void loadRecommendations();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!listData || listData.recommendations.length === 0) {
      setSelectedSkuId("");
      return;
    }

    const exists = listData.recommendations.some((item) => item.sku_id === selectedSkuId);
    if (!exists) {
      setSelectedSkuId("");
    }
  }, [listData, selectedSkuId]);

  useEffect(() => {
    if (!selectedSkuId) {
      setRecommendation(null);
      setForecast(null);
      setIsRecommendationLoading(false);
      setIsForecastLoading(false);
      return;
    }

    const controller = new AbortController();

    async function loadRecommendationDetail() {
      setIsRecommendationLoading(true);
      setRecommendationError(null);
      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/inventory/recommendations/${selectedSkuId}`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
          throw new Error(payload?.detail ?? "Recommendation detail is not available for this SKU.");
        }

        const payload = (await response.json()) as InventoryRecommendation;
        setRecommendation(payload);
      } catch (error) {
        if (controller.signal.aborted) return;
        const message = error instanceof Error ? error.message : "Recommendation detail is not available for this SKU.";
        setRecommendation(null);
        setRecommendationError(message);
      } finally {
        if (!controller.signal.aborted) {
          setIsRecommendationLoading(false);
        }
      }
    }

    async function loadForecast() {
      setIsForecastLoading(true);
      setForecastError(null);
      setActiveHorizon("30");

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/forecast/${selectedSkuId}?horizon=all`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
          throw new Error(payload?.detail ?? "Forecast data is not available for this SKU yet.");
        }

        const payload = (await response.json()) as ForecastResponse;
        setForecast(payload);
      } catch (error) {
        if (controller.signal.aborted) return;
        const message = error instanceof Error ? error.message : "Unable to load forecast data right now.";
        setForecast(null);
        setForecastError(message);
      } finally {
        if (!controller.signal.aborted) {
          setIsForecastLoading(false);
        }
      }
    }

    void loadRecommendationDetail();
    void loadForecast();
    return () => controller.abort();
  }, [selectedSkuId]);

  useEffect(() => {
    setApprovalError(null);
    setIsReorderApproved(false);
    setIsApprovalLoading(false);
    setPersistedDecisionStatus(null);
    setAlternateNotice(null);
    setShowWarnings(false);
    setShowForecastSection(false);
    setShowProjectionSection(false);
  }, [selectedSkuId]);

  useEffect(() => {
    if (!selectedSkuId) {
      return undefined;
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSelectedSkuId("");
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [selectedSkuId]);

  useEffect(() => {
    if (!alternateNotice) {
      return undefined;
    }

    const timeoutId = window.setTimeout(() => {
      setAlternateNotice(null);
    }, 3000);

    return () => window.clearTimeout(timeoutId);
  }, [alternateNotice]);

  const selectedListItem =
    filteredRecommendations.find((item) => item.sku_id === selectedSkuId) ||
    listData?.recommendations.find((item) => item.sku_id === selectedSkuId) ||
    null;
  const detailItem = recommendation ?? selectedListItem;
  const decisionCardId = detailItem ? buildDecisionCardId(detailItem.sku_id, detailItem.generated_at) : null;
  const decisionStatusFromList =
    decisionCardId && decisions.find((card) => card.card_id === decisionCardId)?.status
      ? decisions.find((card) => card.card_id === decisionCardId)?.status
      : null;
  const decisionStatus = persistedDecisionStatus ?? decisionStatusFromList;
  const chartData = forecastSeries(forecast, activeHorizon);
  const criticalSkuCount = filteredRecommendations.filter((item) => item.urgency_tier === "Critical").length;
  const highRiskSkuCount = filteredRecommendations.filter((item) => item.urgency_tier === "High").length;
  const stockedOutCount = filteredRecommendations.filter((item) => item.current_inventory === 0).length;
  const totalReorderCost = filteredRecommendations
    .filter((item) => item.urgency_tier === "Critical" || item.urgency_tier === "High")
    .reduce((sum, item) => sum + item.estimated_reorder_cost, 0);
  const averageDaysToStockout = (() => {
    const eligibleItems = filteredRecommendations.filter((item) => item.days_until_stockout > 0);
    if (eligibleItems.length === 0) {
      return 0;
    }

    return Math.round(
      eligibleItems.reduce((sum, item) => sum + item.days_until_stockout, 0) / eligibleItems.length,
    );
  })();

  useEffect(() => {
    setIsReorderApproved(decisionStatus === "approved");
    if (decisionStatus === "approved") {
      setApprovalError(null);
    }
  }, [decisionStatus]);

  useEffect(() => {
    if (!decisionCardId) {
      setPersistedDecisionStatus(null);
      return;
    }

    const controller = new AbortController();

    async function loadDecisionStatus() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/decision/${decisionCardId}/status`, {
          signal: controller.signal,
        });

        if (response.status === 404) {
          setPersistedDecisionStatus(null);
          return;
        }

        if (!response.ok) {
          setPersistedDecisionStatus(null);
          return;
        }

        const payload = (await response.json()) as { current_state?: string; status?: string };
        const nextStatus = payload.current_state ?? payload.status ?? null;

        if (nextStatus === "approved" || nextStatus === "rejected" || nextStatus === "pending") {
          setPersistedDecisionStatus(nextStatus);
        } else {
          setPersistedDecisionStatus(null);
        }
      } catch {
        if (!controller.signal.aborted) {
          setPersistedDecisionStatus(null);
        }
      }
    }

    void loadDecisionStatus();
    return () => controller.abort();
  }, [decisionCardId]);

  async function handleApproveReorder() {
    if (!detailItem || !decisionCardId) {
      return;
    }

    if (decisionStatus === "approved") {
      setApprovalError(null);
      setIsReorderApproved(true);
      return;
    }

    setIsApprovalLoading(true);
    setApprovalError(null);

    try {
      await approveCard(decisionCardId);
      setIsReorderApproved(true);
      setPersistedDecisionStatus("approved");
      setApprovalError(null);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unable to approve reorder right now.";
      if (message.includes("Cannot transition from approved to approved")) {
        setPersistedDecisionStatus("approved");
        setIsReorderApproved(true);
        setApprovalError(null);
      } else if (message.includes("Cannot transition from rejected to approved")) {
        setPersistedDecisionStatus("rejected");
        setIsReorderApproved(false);
        setApprovalError("This recommendation has already been rejected.");
      } else {
        setApprovalError(message);
        setIsReorderApproved(false);
      }
    } finally {
      setIsApprovalLoading(false);
    }
  }

  function handleAlternateSupplierClick() {
    if (!detailItem?.alternate_supplier?.supplier_name) {
      return;
    }

    setAlternateNotice("Alternate supplier noted - logged for review");
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Inventory intelligence"
        subtitle={
          isListLoading
            ? "AI-optimised reorder recommendations across your SKU network"
            : `AI-optimised reorder recommendations across ${filteredRecommendations.length.toLocaleString()} SKUs`
        }
        lastUpdated={listData?.generated_at ?? listData?.recommendations[0]?.generated_at ?? null}
      />

      <section className="space-y-6">
        <div className="space-y-6">
          <Card className="rounded-xl">
            <CardContent className="grid gap-4 p-6 md:grid-cols-[minmax(0,1fr)_180px_180px_180px]">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  placeholder="Search SKU, product, or supplier..."
                  className="pl-9"
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                />
              </div>
              <Select value={categoryFilter} onValueChange={setCategoryFilter}>
                <SelectTrigger>
                  <SelectValue placeholder="Category" />
                </SelectTrigger>
                <SelectContent>
                  {availableCategories.map((option) => (
                    <SelectItem key={option} value={option}>
                      {option}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={warehouseFilter} onValueChange={setWarehouseFilter}>
                <SelectTrigger>
                  <SelectValue placeholder="Warehouse" />
                </SelectTrigger>
                <SelectContent>
                  {availableWarehouses.map((option) => (
                    <SelectItem key={option} value={option}>
                      {option}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={urgencyFilter} onValueChange={(value) => setUrgencyFilter(value as "All" | UrgencyTier)}>
                <SelectTrigger>
                  <SelectValue placeholder="Urgency tier" />
                </SelectTrigger>
                <SelectContent>
                  {URGENCY_OPTIONS.map((option) => (
                    <SelectItem key={option} value={option}>
                      {option}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </CardContent>
          </Card>

          <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
            {isListLoading ? (
              <>
                <StatCard label="Critical SKUs" value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />} accent="red" />
                <StatCard label="At risk SKUs" value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />} accent="amber" />
                <StatCard label="Total reorder cost" value={<div className="h-8 w-20 animate-pulse rounded bg-white/10" />} accent="white" />
                <StatCard label="Avg days to stockout" value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />} accent="white" />
                <StatCard label="Stocked out now" value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />} accent="red" />
              </>
            ) : (
              <>
                <StatCard label="Critical SKUs" value={criticalSkuCount.toLocaleString()} sub="Immediate reorder exposure" accent="red" />
                <StatCard label="At risk SKUs" value={highRiskSkuCount.toLocaleString()} sub="Monitor closely this cycle" accent="amber" />
                <StatCard label="Total reorder cost" value={formatCostShort(totalReorderCost)} sub="Critical and High recommendations" accent="white" />
                <StatCard label="Avg days to stockout" value={`${averageDaysToStockout} days`} sub="Excludes already stocked out SKUs" accent="white" />
                <StatCard label="Stocked out now" value={stockedOutCount.toLocaleString()} sub="Immediate escalation required" accent="red" />
              </>
            )}
          </section>

          <Card className="rounded-xl">
            <CardHeader className="flex flex-row items-start justify-between gap-4">
              <div className="space-y-1">
                <CardTitle>Inventory Recommendations</CardTitle>
                <CardDescription>Live optimizer output sorted by urgency and stockout exposure.</CardDescription>
              </div>
              {listData ? (
                <Badge variant="outline" className="border-border bg-muted/40 text-muted-foreground">
                  {filteredRecommendations.length} visible
                </Badge>
              ) : null}
            </CardHeader>
            <CardContent className="p-0">
              {isListLoading ? (
                <div className="p-6">
                  <LoadingSkeleton rows={8} />
                </div>
              ) : listError ? (
                <div className="p-6">
                  <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-6 text-sm text-red-400">
                    Unable to load data - please refresh
                  </div>
                </div>
              ) : filteredRecommendations.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon="check"
                    title="No reorder recommendations"
                    subtitle="All SKUs are within healthy inventory thresholds."
                  />
                </div>
              ) : (
                <div className="max-h-[calc(100vh-19rem)] overflow-y-auto">
                  <Table className="min-w-[980px]">
                    <TableHeader className="sticky top-0 z-10 bg-card [&_tr]:border-border">
                      <TableRow className="hover:bg-card">
                        <TableHead><SortableHead label="Product Name" /></TableHead>
                        <TableHead><SortableHead label="Current Inventory" /></TableHead>
                        <TableHead><SortableHead label="Reorder Point" /></TableHead>
                        <TableHead><SortableHead label="Days to Stockout" /></TableHead>
                        <TableHead><SortableHead label="Primary Supplier" /></TableHead>
                        <TableHead><SortableHead label="Urgency" /></TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredRecommendations.map((item) => (
                        <TableRow
                          key={item.sku_id}
                          role="button"
                          tabIndex={0}
                          onClick={() => setSelectedSkuId(item.sku_id)}
                          onKeyDown={(event) => {
                            if (event.key === "Enter" || event.key === " ") {
                              event.preventDefault();
                              setSelectedSkuId(item.sku_id);
                            }
                          }}
                          className={cn(
                            "cursor-pointer border-l-4 transition-colors hover:bg-white/5",
                            urgencyAccentClasses(item.urgency_tier),
                            item.current_inventory === 0 && "bg-red-500/5",
                            item.sku_id === selectedSkuId && "bg-muted/50",
                          )}
                        >
                          <TableCell>
                            <div className="space-y-2">
                              <div>
                                <p className="min-w-[200px] font-medium text-white">{item.sku_name}</p>
                                <p className="text-xs text-gray-500">{item.category}</p>
                                <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-white/10">
                                  <div
                                    className={cn("h-full rounded-full", stockFillClasses(item.urgency_tier))}
                                    style={{ width: `${Math.max(0, Math.min((item.current_inventory / Math.max(item.reorder_point, 1)) * 100, 100))}%` }}
                                  />
                                </div>
                              </div>
                              <div className="flex flex-wrap gap-2">
                                {item.current_inventory === 0 ? (
                                  <span className="rounded-full border border-red-500/30 bg-red-500/20 px-2 py-0.5 text-[11px] font-medium text-red-300">
                                    Stocked out
                                  </span>
                                ) : null}
                                {item.current_inventory > 0 && item.current_inventory < item.reorder_point ? (
                                  <span className="rounded-full border border-amber-500/30 bg-amber-500/20 px-2 py-0.5 text-[11px] font-medium text-amber-300">
                                    Below reorder
                                  </span>
                                ) : null}
                              </div>
                            </div>
                          </TableCell>
                          <TableCell>{item.current_inventory.toLocaleString()}</TableCell>
                          <TableCell>{Math.round(item.reorder_point).toLocaleString()}</TableCell>
                          <TableCell>
                            <div className="space-y-1">
                              <span className={cn("inline-flex rounded-full px-2 py-0.5 text-xs font-medium", daysChipClasses(item.days_until_stockout))}>
                                {item.days_until_stockout === 0 ? "Stocked out" : `${item.days_until_stockout} days`}
                              </span>
                              <p className="text-xs text-gray-500">{formatCost(item.estimated_reorder_cost)}</p>
                            </div>
                          </TableCell>
                          <TableCell>
                            <div className="space-y-1">
                              <p className="font-semibold">{item.primary_supplier_name}</p>
                              <UrgencyBadge tier={normalizeUrgencyTier(item.primary_supplier_risk_tier)} />
                            </div>
                          </TableCell>
                          <TableCell>
                            <UrgencyBadge tier={normalizeUrgencyTier(item.urgency_tier)} />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {selectedSkuId ? (
          <div
            className="fixed inset-0 z-50 flex items-start justify-center bg-black/75 p-4 backdrop-blur-sm sm:justify-end sm:p-6"
            onClick={() => setSelectedSkuId("")}
          >
            <div
              className="mt-4 h-[calc(100vh-2rem)] w-full max-w-[560px] overflow-y-auto rounded-2xl border border-white/10 bg-gray-900 p-5 shadow-2xl sm:mt-0 sm:h-[calc(100vh-3rem)]"
              onClick={(event) => event.stopPropagation()}
            >
              <Card className="rounded-xl border-white/10 bg-gray-800">
            <CardHeader className="border-b border-border/60 pb-4">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-2">
                  <CardTitle className="text-lg font-medium text-white">{detailItem?.sku_name ?? "Inventory review workspace"}</CardTitle>
                  <CardDescription>
                    {detailItem
                      ? `${detailItem.category} · ${detailItem.warehouse_region}`
                      : "Click a stock row to review forecast posture and replenishment guidance."}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  {detailItem ? (
                    <UrgencyBadge tier={normalizeUrgencyTier(detailItem.urgency_tier)} />
                  ) : null}
                  <button
                    type="button"
                    onClick={() => setSelectedSkuId("")}
                    className="rounded-full border border-white/10 p-2 text-gray-400 transition-colors hover:bg-white/5 hover:text-white"
                    aria-label="Close inventory recommendation"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>

              {detailItem ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  <StatTile label="Current Inventory" value={`${detailItem.current_inventory.toLocaleString()} units`} />
                  <StatTile label="Days To Stockout" value={detailItem.days_until_stockout.toLocaleString()} />
                </div>
              ) : null}
            </CardHeader>

            <CardContent className="space-y-6 p-6">
              {detailItem?.days_until_stockout === 0 ? (
                <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400">
                  <div className="flex items-center gap-2">
                    <TriangleAlert className="h-4 w-4" />
                    <span>This SKU is currently stocked out. Immediate reorder required.</span>
                  </div>
                </div>
              ) : null}

              {detailItem ? (
                <div className="rounded-xl border border-white/10 bg-gray-800/80 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className={sectionHeadingClasses()}>Quick action</p>
                      <p className="text-base font-semibold text-white">Replenishment summary</p>
                      <p className="mt-2 text-sm leading-6 text-gray-400">{detailItem.explanation}</p>
                    </div>
                    <UrgencyBadge tier={normalizeUrgencyTier(detailItem.urgency_tier)} />
                  </div>

                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    <StatTile label="Reorder quantity" value={`${detailItem.reorder_quantity.toLocaleString()} units`} />
                    <StatTile label="Total reorder cost" value={formatCost(detailItem.estimated_reorder_cost)} />
                    <StatTile label="Current inventory" value={`${detailItem.current_inventory.toLocaleString()} units`} />
                    <StatTile
                      label="Days to stockout"
                      value={detailItem.days_until_stockout === 0 ? "Stocked out" : `${detailItem.days_until_stockout} days`}
                    />
                  </div>

                  <div className="mt-4 space-y-3">
                    {alternateNotice ? (
                      <div className="rounded-lg border border-blue-500/30 bg-blue-500/10 px-3 py-2 text-sm text-blue-200">
                        {alternateNotice}
                      </div>
                    ) : null}

                    {detailItem.alternate_supplier ? (
                      <button
                        type="button"
                        onClick={handleAlternateSupplierClick}
                        className="w-full rounded-lg border border-white/20 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5"
                      >
                        Switch to {detailItem.alternate_supplier.supplier_name}
                      </button>
                    ) : null}

                    {decisionStatus === "approved" || isReorderApproved ? (
                      <div className="rounded-lg border border-green-500/30 bg-green-500/10 px-4 py-3 text-center text-sm font-medium text-green-300">
                        Reorder approved
                      </div>
                    ) : decisionStatus === "rejected" ? (
                      <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-center text-sm font-medium text-red-300">
                        Recommendation rejected
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleApproveReorder()}
                        disabled={isApprovalLoading}
                        className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-70"
                      >
                        {isApprovalLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                        <span>Approve reorder - {formatCost(detailItem.estimated_reorder_cost)}</span>
                      </button>
                    )}

                    {approvalError ? <p className="text-sm text-red-300">{approvalError}</p> : null}
                  </div>
                </div>
              ) : null}

              <Card className="rounded-xl border-border/60 bg-background/60 shadow-none">
                <CardHeader className="gap-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className={sectionHeadingClasses()}>Forecast</p>
                      <CardTitle>Demand Forecast</CardTitle>
                      <CardDescription>
                        Weighted moving average forecast for the selected SKU, adjusted for seasonality and active risk events.
                      </CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {(["7", "30", "90"] as ForecastHorizon[]).map((horizon) => (
                        <button
                          key={horizon}
                          type="button"
                          onClick={() => setActiveHorizon(horizon)}
                          className={cn(
                            "rounded-full border px-3 py-1 text-xs font-semibold transition-colors",
                            activeHorizon === horizon
                              ? "border-primary bg-primary text-primary-foreground"
                              : "border-border bg-background text-muted-foreground hover:bg-muted",
                          )}
                        >
                          {HORIZON_LABELS[horizon]}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <div>
                      <p className="text-sm font-semibold">{detailItem?.sku_name ?? "No SKU selected"}</p>
                      <p className="text-xs text-muted-foreground">{detailItem?.sku_id ?? "Select a recommendation from the table"}</p>
                    </div>
                    {forecast ? (
                      <Badge variant="outline" className={trendBadgeClasses(forecast.trend_direction)}>
                        {forecast.trend_direction === "rising"
                          ? "Rising"
                          : forecast.trend_direction === "falling"
                            ? "Falling"
                            : "Stable"}
                      </Badge>
                    ) : null}
                    {forecast ? (
                      <span className="text-xs text-muted-foreground">
                        Confidence {Math.round(forecast.confidence_score * 100)}%
                      </span>
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {isForecastLoading ? (
                    <div className="space-y-4">
                      <div className="h-8 w-56 animate-pulse rounded-lg bg-muted/60" />
                      <div className="h-[280px] animate-pulse rounded-xl bg-muted/50" />
                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="h-16 animate-pulse rounded-xl bg-muted/50" />
                        <div className="h-16 animate-pulse rounded-xl bg-muted/50" />
                        <div className="h-16 animate-pulse rounded-xl bg-muted/50" />
                      </div>
                    </div>
                  ) : forecastError || chartData.length === 0 ? (
                    <EmptyState
                      icon="search"
                      title="Forecast unavailable"
                      subtitle={forecastError ?? "Forecast data will appear here once the pipeline runs for this SKU."}
                    />
                  ) : (
                    <>
                      {forecast && forecast.risk_event_adjustment > 1 ? (
                        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
                          Warning: demand adjusted +{Math.round((forecast.risk_event_adjustment - 1) * 100)}% due to active risk
                          event{forecast.risk_event_id ? ` (${forecast.risk_event_id})` : ""}.
                        </div>
                      ) : null}

                      {forecast?.data_warning ? (
                        <div className="rounded-xl border border-dashed bg-muted/20 px-4 py-3 text-sm text-muted-foreground">
                          {forecast.data_warning}
                        </div>
                      ) : null}

                      <ChartContainer
                        className="h-[300px]"
                        config={{
                          predicted: { label: "Predicted units", color: "hsl(var(--primary))" },
                          band: { label: "Confidence band", color: "hsl(var(--primary))" },
                        }}
                      >
                        <ResponsiveContainer width="100%" height="100%">
                          <AreaChart data={chartData} margin={{ top: 16, right: 12, left: -8, bottom: 0 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                            <XAxis dataKey="shortDate" tickLine={false} axisLine={false} tickMargin={8} />
                            <YAxis tickLine={false} axisLine={false} tickMargin={8} />
                            <Tooltip content={<ChartTooltipContent valueFormatter={(value) => `${value.toLocaleString()} units`} />} />
                            <Area type="monotone" dataKey="lower_bound" stackId="confidence" stroke="transparent" fill="transparent" />
                            <Area
                              type="monotone"
                              dataKey="confidence_span"
                              stackId="confidence"
                              stroke="transparent"
                              fill="var(--color-band)"
                              fillOpacity={0.16}
                            />
                            <Line
                              type="monotone"
                              dataKey="predicted_units"
                              name="Predicted units"
                              stroke="var(--color-predicted)"
                              strokeWidth={2.5}
                              dot={false}
                            />
                          </AreaChart>
                        </ResponsiveContainer>
                      </ChartContainer>

                      <div className="grid gap-3 sm:grid-cols-3">
                        <StatTile
                          label="First 7 Days Total"
                          value={`${forecast!.horizon_7.reduce((sum, point) => sum + point.predicted_units, 0).toLocaleString()} units`}
                        />
                        <StatTile
                          label="30-Day Average"
                          value={`${Math.round(
                            forecast!.horizon_30.reduce((sum, point) => sum + point.predicted_units, 0) /
                              Math.max(1, forecast!.horizon_30.length),
                          ).toLocaleString()} units/day`}
                        />
                        <StatTile
                          label="Seasonality"
                          value={forecast!.seasonality_applied ? "Monthly uplift applied" : "No seasonal adjustment"}
                        />
                      </div>
                    </>
                  )}
                </CardContent>
              </Card>

              <div>
                <p className={sectionHeadingClasses()}>Inventory projection</p>
                <InventoryProjectionChart recommendation={detailItem} />
              </div>

              <Card className="rounded-xl border-border/60 bg-background/60 shadow-none">
                <CardHeader>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className={sectionHeadingClasses()}>Reorder recommendation</p>
                      <CardTitle>Reorder Recommendation</CardTitle>
                      <CardDescription>
                        Inventory policy, stockout exposure, and supplier-aware replenishment recommendation.
                      </CardDescription>
                    </div>
                    {detailItem ? (
                      <UrgencyBadge tier={normalizeUrgencyTier(detailItem.urgency_tier)} />
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {isRecommendationLoading ? (
                    <div className="space-y-4">
                      <div className="h-20 animate-pulse rounded-xl bg-muted/50" />
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div className="h-20 animate-pulse rounded-xl bg-muted/50" />
                        <div className="h-20 animate-pulse rounded-xl bg-muted/50" />
                        <div className="h-20 animate-pulse rounded-xl bg-muted/50" />
                        <div className="h-20 animate-pulse rounded-xl bg-muted/50" />
                      </div>
                      <div className="h-24 animate-pulse rounded-xl bg-muted/50" />
                      <div className="h-24 animate-pulse rounded-xl bg-muted/50" />
                    </div>
                  ) : recommendationError || !detailItem ? (
                    <EmptyState
                      icon="inbox"
                      title="No recommendation selected"
                      subtitle={recommendationError ?? "Select a recommendation from the table to inspect reorder guidance."}
                    />
                  ) : (
                    <>
                      <div className="rounded-xl border bg-background/70 p-4">
                        <p className="text-sm leading-6 text-muted-foreground">{detailItem.explanation}</p>
                      </div>
                      <div className="grid gap-x-6 gap-y-3 sm:grid-cols-[160px_minmax(0,1fr)]">
                        <p className="text-xs text-gray-500">Reorder quantity</p>
                        <p className="text-sm text-white">{detailItem.reorder_quantity.toLocaleString()} units</p>
                        <p className="text-xs text-gray-500">Unit cost</p>
                        <p className="text-sm text-white">{formatCost(detailItem.unit_cost)}</p>
                        <p className="text-xs text-gray-500">Total reorder cost</p>
                        <p className="text-sm text-white">{formatCost(detailItem.estimated_reorder_cost)}</p>
                        <p className="text-xs text-gray-500">Lead time (raw)</p>
                        <p className="text-sm text-white">{detailItem.lead_time_days_raw} days</p>
                        <p className="text-xs text-gray-500">Lead time (adjusted)</p>
                        <p className="text-sm text-white">{detailItem.lead_time_days_adjusted.toFixed(1)} days</p>
                        <p className="text-xs text-gray-500">Safety stock</p>
                        <p className="text-sm text-white">
                          {detailItem.safety_stock_adjusted.toFixed(2)} units ({formatSafetyStockMethod(detailItem.safety_stock_method)})
                        </p>
                      </div>
                      <div className="rounded-xl border bg-background/70 p-4">
                        <p className={sectionHeadingClasses()}>Supplier</p>
                        <div className="grid gap-3 sm:grid-cols-2">
                          <StatTile label="Raw buffer" value={`${detailItem.safety_stock_raw.toFixed(2)} units`} />
                          <StatTile label="Service level" value={`Z-score ${detailItem.service_level_z}`} />
                        </div>
                      </div>
                      <div className="rounded-xl border bg-background/70 p-4">
                        <div className="mb-3 space-y-3">
                          <div>
                            <p className="font-semibold">Lead Time and Supplier Risk</p>
                            <div className="mt-2 flex flex-wrap items-center gap-2">
                              <span className="text-sm text-white">{detailItem.primary_supplier_name}</span>
                              <UrgencyBadge tier={normalizeUrgencyTier(detailItem.primary_supplier_risk_tier)} />
                            </div>
                            <p className="mt-2 text-sm text-muted-foreground">
                              Lead time adjusted ×{detailItem.supplier_risk_modifier.toFixed(1)} due to supplier risk
                            </p>
                          </div>
                          {isSupplierRiskElevated(detailItem.primary_supplier_risk_tier) ? (
                            <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
                              Supplier risk is elevated - consider alternate supplier
                            </div>
                          ) : null}
                        </div>
                        <div className="grid gap-3 sm:grid-cols-2">
                          <StatTile label="Raw Lead Time" value={`${detailItem.lead_time_days_raw} days`} />
                          <StatTile label="Adjusted Lead Time" value={`${detailItem.lead_time_days_adjusted.toFixed(1)} days`} />
                        </div>
                      </div>
                      {detailItem.alternate_supplier ? (
                        <div className="rounded-xl border bg-background/70 p-4">
                          <p className={sectionHeadingClasses()}>Supplier</p>
                          <div className="mb-3 flex items-center justify-between gap-3">
                            <div>
                              <p className="font-semibold">Alternate Supplier</p>
                              <p className="text-sm text-muted-foreground">
                                {detailItem.alternate_supplier.supplier_name ?? "No alternate supplier identified"}
                              </p>
                            </div>
                            {detailItem.alternate_supplier.risk_tier ? <UrgencyBadge tier={normalizeUrgencyTier(detailItem.alternate_supplier.risk_tier)} /> : null}
                          </div>
                          {detailItem.alternate_supplier.note ? (
                            <p className="text-sm text-muted-foreground">{detailItem.alternate_supplier.note}</p>
                          ) : null}
                        </div>
                      ) : null}
                      {detailItem.data_warnings.length > 0 ? (
                        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
                          <p className={sectionHeadingClasses()}>Warnings</p>
                          <p className="mb-2 text-sm font-semibold text-amber-300">Data warnings</p>
                          <button
                            type="button"
                            onClick={() => setShowWarnings((current) => !current)}
                            className="text-sm font-medium text-amber-300"
                          >
                            {showWarnings
                              ? `Hide warnings (${detailItem.data_warnings.length})`
                              : `Show warnings (${detailItem.data_warnings.length})`}
                          </button>
                          {showWarnings ? (
                            <div className="mt-3 flex flex-wrap gap-2">
                              {detailItem.data_warnings.map((warning) => (
                                <span
                                  key={warning}
                                  className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-xs text-amber-200"
                                >
                                  <AlertTriangle className="h-3 w-3" />
                                  {warning}
                                </span>
                              ))}
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </>
                  )}
                </CardContent>
              </Card>
            </CardContent>
          </Card>
            </div>
          </div>
        ) : null}
      </section>
    </div>
  );
}
