"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Search, TriangleAlert, X } from "lucide-react";

import { Input } from "@/components/ui/input";
import {
  EmptyState,
  formatDatetime,
  LoadingSkeleton,
  PageHeader,
  StatCard,
  URGENCY_CONFIG,
  UrgencyBadge,
} from "@/lib/ux";
import { cn } from "@/lib/utils";
import type {
  AlternateSupplier,
  SupplierRiskListResponse,
  SupplierRiskScore,
  SupplierSkuLink,
} from "@/types/supplierRisk";

type InventoryRecommendationContext = {
  sku_id: string;
  sku_name: string;
  primary_supplier_id: string;
  alternate_supplier: AlternateSupplier;
};

type InventoryRecommendationListResponse = {
  recommendations: InventoryRecommendationContext[];
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const TIER_FILTERS = ["All", "Critical", "Elevated", "Guarded", "Low"] as const;

function toneClasses(filter: (typeof TIER_FILTERS)[number]) {
  if (filter === "Critical") return "border-red-500/30 bg-red-500/20 text-white";
  if (filter === "Elevated") return "border-amber-500/30 bg-amber-500/20 text-white";
  if (filter === "Guarded") return "border-blue-500/30 bg-blue-500/20 text-white";
  if (filter === "Low") return "border-green-500/30 bg-green-500/20 text-white";
  return "border-white/20 bg-white/10 text-white";
}

function resolveTierKey(tier: string): keyof typeof URGENCY_CONFIG {
  if (tier === "Critical") return "Critical";
  if (tier === "Elevated") return "High";
  if (tier === "Guarded") return "Guarded";
  return "Low";
}

function scoreFillClass(tier: string): string {
  return URGENCY_CONFIG[resolveTierKey(tier)].dot;
}

function rowBorderClass(tier: string): string {
  return URGENCY_CONFIG[resolveTierKey(tier)].border;
}

function rowTintClass(tier: string): string {
  return tier === "Critical" ? "bg-red-500/5" : "";
}

function enrichSuppliers(
  suppliers: SupplierRiskScore[],
  inventoryRecommendations: InventoryRecommendationContext[],
) {
  const skuMap = new Map<string, SupplierSkuLink[]>();
  const alternateMap = new Map<string, AlternateSupplier>();

  inventoryRecommendations.forEach((recommendation) => {
    const current = skuMap.get(recommendation.primary_supplier_id) ?? [];
    current.push({
      sku_id: recommendation.sku_id,
      sku_name: recommendation.sku_name,
    });
    skuMap.set(recommendation.primary_supplier_id, current);

    if (!alternateMap.has(recommendation.primary_supplier_id) && recommendation.alternate_supplier) {
      alternateMap.set(recommendation.primary_supplier_id, recommendation.alternate_supplier);
    }
  });

  return suppliers.map((supplier) => ({
    ...supplier,
    skus_supplied: skuMap.get(supplier.supplier_id) ?? [],
    alternate_supplier: alternateMap.get(supplier.supplier_id) ?? null,
  }));
}

export default function SuppliersPage() {
  const [listData, setListData] = useState<SupplierRiskListResponse | null>(null);
  const [inventoryContext, setInventoryContext] = useState<InventoryRecommendationContext[]>([]);
  const [listError, setListError] = useState<string | null>(null);
  const [isListLoading, setIsListLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [tierFilter, setTierFilter] = useState<(typeof TIER_FILTERS)[number]>("All");
  const [selectedSupplierId, setSelectedSupplierId] = useState<string | null>(null);
  const [detailCache, setDetailCache] = useState<Record<string, SupplierRiskScore>>({});
  const [detailError, setDetailError] = useState<string | null>(null);
  const [isDetailLoading, setIsDetailLoading] = useState(false);

  const loadSupplierPage = useCallback(async () => {
    setIsListLoading(true);
    setListError(null);

    try {
      const [supplierResponse, inventoryResponse] = await Promise.allSettled([
        fetch(`${API_BASE_URL}/api/v1/supplier-risk`),
        fetch(`${API_BASE_URL}/api/v1/inventory/recommendations`),
      ]);

      if (supplierResponse.status !== "fulfilled" || !supplierResponse.value.ok) {
        throw new Error("Unable to load data - please refresh");
      }

      const supplierPayload = (await supplierResponse.value.json()) as SupplierRiskListResponse;
      setListData(supplierPayload);

      if (inventoryResponse.status === "fulfilled" && inventoryResponse.value.ok) {
        const inventoryPayload = (await inventoryResponse.value.json()) as InventoryRecommendationListResponse;
        setInventoryContext(inventoryPayload.recommendations);
      } else {
        setInventoryContext([]);
      }
    } catch (caughtError) {
      const message = caughtError instanceof Error ? caughtError.message : "Unable to load data - please refresh";
      setListData(null);
      setInventoryContext([]);
      setListError(message);
    } finally {
      setIsListLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSupplierPage();
  }, [loadSupplierPage]);

  const enrichedSuppliers = useMemo(() => {
    if (!listData) {
      return [];
    }
    return enrichSuppliers(listData.suppliers, inventoryContext);
  }, [inventoryContext, listData]);

  const filteredSuppliers = useMemo(() => {
    return enrichedSuppliers
      .filter((supplier) => {
        const matchesTier = tierFilter === "All" || supplier.risk_tier === tierFilter;
        const haystack = `${supplier.supplier_name} ${supplier.country} ${supplier.region}`.toLowerCase();
        return matchesTier && haystack.includes(searchTerm.trim().toLowerCase());
      })
      .sort(
        (left, right) =>
          right.final_score - left.final_score || left.supplier_name.localeCompare(right.supplier_name),
      );
  }, [enrichedSuppliers, searchTerm, tierFilter]);

  const selectedSupplier = selectedSupplierId ? detailCache[selectedSupplierId] ?? null : null;
  const selectedListSupplier = selectedSupplierId
    ? enrichedSuppliers.find((supplier) => supplier.supplier_id === selectedSupplierId) ?? null
    : null;
  const detailSupplier = selectedSupplier ?? selectedListSupplier;
  const dependentSkus = detailSupplier?.skus_supplied ?? [];
  const guardedCount = useMemo(
    () => enrichedSuppliers.filter((supplier) => supplier.risk_tier === "Guarded").length,
    [enrichedSuppliers],
  );
  const lowCount = useMemo(
    () => enrichedSuppliers.filter((supplier) => supplier.risk_tier === "Low").length,
    [enrichedSuppliers],
  );

  const openSupplier = useCallback(
    async (supplierId: string) => {
      setSelectedSupplierId(supplierId);
      setDetailError(null);

      if (detailCache[supplierId]) {
        return;
      }

      setIsDetailLoading(true);

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/supplier-risk/${supplierId}`);
        if (!response.ok) {
          throw new Error("Unable to load data - please refresh");
        }

        const payload = (await response.json()) as SupplierRiskScore;
        setDetailCache((current) => ({
          ...current,
          [supplierId]: enrichSuppliers([payload], inventoryContext)[0],
        }));
      } catch (caughtError) {
        const message = caughtError instanceof Error ? caughtError.message : "Unable to load data - please refresh";
        setDetailError(message);
      } finally {
        setIsDetailLoading(false);
      }
    },
    [detailCache, inventoryContext],
  );

  useEffect(() => {
    if (!selectedSupplierId) {
      return undefined;
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSelectedSupplierId(null);
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [selectedSupplierId]);

  const lastUpdated = listData?.generated_at ?? enrichedSuppliers[0]?.generated_at ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Supplier intelligence"
        subtitle="Continuous risk monitoring across your supplier network"
        lastUpdated={lastUpdated}
      />

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {isListLoading ? (
          <>
            <StatCard
              label="Total suppliers"
              value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />}
              accent="white"
            />
            <StatCard
              label="Critical"
              value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />}
              accent="red"
            />
            <StatCard
              label="Elevated"
              value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />}
              accent="amber"
            />
            <StatCard
              label="Guarded"
              value={<div className="h-8 w-16 animate-pulse rounded bg-white/10" />}
              accent="blue"
            />
          </>
        ) : (
          <>
            <StatCard
              label="Total suppliers"
              value={(listData?.total_count ?? 0).toLocaleString()}
              sub="Scored in the latest run"
              accent="white"
            />
            <StatCard
              label="Critical"
              value={(listData?.critical_count ?? 0).toLocaleString()}
              sub="Immediate intervention candidates"
              accent="red"
            />
            <StatCard
              label="Elevated"
              value={(listData?.elevated_count ?? 0).toLocaleString()}
              sub="Active watchlist suppliers"
              accent="amber"
            />
            <StatCard
              label="Guarded"
              value={(listData?.guarded_count ?? guardedCount).toLocaleString()}
              sub={`${lowCount.toLocaleString()} low-risk suppliers`}
              accent="blue"
            />
          </>
        )}
      </section>

      <section className="rounded-xl border border-white/10 bg-gray-800 p-4">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div className="relative max-w-md flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
            <Input
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
              placeholder="Search supplier name..."
              className="pl-9"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {TIER_FILTERS.map((filter) => {
              const isActive = tierFilter === filter;
              return (
                <button
                  key={filter}
                  type="button"
                  onClick={() => setTierFilter(filter)}
                  className={cn(
                    "rounded-full border px-3 py-1 text-sm transition-colors",
                    isActive ? toneClasses(filter) : "border-white/10 text-gray-400 hover:bg-white/5",
                  )}
                >
                  {filter}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-white/10 bg-gray-800">
        <div className="border-b border-white/10 px-4 py-3">
          <h2 className="text-sm font-medium text-white">Supplier watchlist</h2>
          <p className="mt-1 text-xs text-gray-500">
            Click a supplier row to open a focused risk review pop-up.
          </p>
        </div>

        <div className="max-h-[64vh] overflow-y-auto">
          {isListLoading ? (
            <div className="p-6">
              <LoadingSkeleton rows={6} />
            </div>
          ) : listError ? (
            <div className="p-6 text-sm text-red-400">Unable to load data - please refresh</div>
          ) : filteredSuppliers.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon="search"
                title="No supplier data"
                subtitle="Supplier risk data will appear here once the pipeline runs."
              />
            </div>
          ) : (
            <table className="w-full table-fixed text-sm">
              <thead className="sticky top-0 z-10 bg-gray-900/95">
                <tr className="border-b border-white/10 text-left text-xs uppercase tracking-wider text-gray-500">
                  <th className="w-[42%] px-4 py-3">Supplier</th>
                  <th className="w-[18%] px-4 py-3">Region</th>
                  <th className="w-[18%] px-4 py-3">Risk score</th>
                  <th className="w-[14%] px-4 py-3">Risk tier</th>
                  <th className="w-[8%] px-4 py-3">Flag</th>
                </tr>
              </thead>
              <tbody>
                {filteredSuppliers.map((supplier) => (
                  <tr
                    key={supplier.supplier_id}
                    role="button"
                    tabIndex={0}
                    onClick={() => void openSupplier(supplier.supplier_id)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        void openSupplier(supplier.supplier_id);
                      }
                    }}
                    className={cn(
                      "cursor-pointer border-l-4 border-white/10 transition-colors hover:bg-white/5",
                      rowBorderClass(supplier.risk_tier),
                      rowTintClass(supplier.risk_tier),
                    )}
                  >
                    <td className="px-4 py-3">
                      <p className="font-medium text-white">{supplier.supplier_name}</p>
                      <p className="mt-1 text-xs text-gray-500">
                        {[supplier.country, supplier.region].filter(Boolean).join(" / ") ||
                          "Location unavailable"}
                      </p>
                      <p className="mt-1 text-[11px] text-gray-600">
                        Updated {formatDatetime(supplier.generated_at)}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-gray-300">{supplier.region || "Unavailable"}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="h-1 w-20 overflow-hidden rounded bg-white/10">
                          <div
                            className={cn("h-full rounded", scoreFillClass(supplier.risk_tier))}
                            style={{ width: `${Math.max(0, Math.min(100, supplier.final_score))}%` }}
                          />
                        </div>
                        <span className="text-xs text-gray-400">{Math.round(supplier.final_score)}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <UrgencyBadge tier={supplier.risk_tier} />
                    </td>
                    <td className="px-4 py-3">
                      {supplier.active_flag_event_id ? (
                        <span className="inline-flex items-center gap-1 text-red-400">
                          <TriangleAlert className="h-4 w-4" />
                          <span className="text-xs">Flagged</span>
                        </span>
                      ) : (
                        <span className="text-gray-600">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {selectedSupplierId ? (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/75 p-4 backdrop-blur-sm sm:justify-end sm:p-6"
          onClick={() => setSelectedSupplierId(null)}
        >
          <aside
            className="mt-4 h-[calc(100vh-2rem)] w-full max-w-[460px] overflow-y-auto rounded-2xl border border-white/10 bg-gray-800 p-5 shadow-2xl sm:mt-0 sm:h-[calc(100vh-3rem)]"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-5 flex items-start justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-wider text-gray-500">Supplier review</p>
                <p className="mt-1 text-sm text-gray-400">
                  Risk context appears only when you open a supplier.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedSupplierId(null)}
                className="rounded-full border border-white/10 p-2 text-gray-400 transition-colors hover:bg-white/5 hover:text-white"
                aria-label="Close supplier review"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {isDetailLoading ? (
              <LoadingSkeleton rows={6} />
            ) : detailError ? (
              <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                Unable to load data - please refresh
              </div>
            ) : !detailSupplier ? (
              <EmptyState
                icon="inbox"
                title="Select a supplier"
                subtitle="Choose a supplier from the table to review risk drivers and impacted SKUs."
              />
            ) : (
              <div className="space-y-5">
                <div>
                  <h2 className="text-lg font-medium text-white">{detailSupplier.supplier_name}</h2>
                  <p className="mt-1 text-sm text-gray-400">
                    {[detailSupplier.country, detailSupplier.region].filter(Boolean).join(" / ") ||
                      "Location unavailable"}
                  </p>
                </div>

                <div className="rounded-xl border border-white/10 bg-gray-900 p-4">
                  <p className="text-xs uppercase tracking-wider text-gray-500">Risk score</p>
                  <p
                    className={cn(
                      "mt-2 text-4xl font-medium",
                      resolveTierKey(detailSupplier.risk_tier) === "Critical"
                        ? "text-red-400"
                        : resolveTierKey(detailSupplier.risk_tier) === "High"
                          ? "text-amber-400"
                          : resolveTierKey(detailSupplier.risk_tier) === "Guarded"
                            ? "text-blue-400"
                            : "text-green-400",
                    )}
                  >
                    {Math.round(detailSupplier.final_score)} / 100
                  </p>
                  <div className="mt-3 flex items-center gap-2">
                    <UrgencyBadge tier={detailSupplier.risk_tier} />
                    <span className="text-sm text-gray-400">Risk tier</span>
                  </div>
                </div>

                {detailSupplier.active_flag_event_id ? (
                  <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-400">
                    <p>Active risk event flagged by operations team</p>
                    <p className="mt-1 text-xs text-red-300">{detailSupplier.active_flag_event_id}</p>
                  </div>
                ) : null}

                <section>
                  <p className="mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500">
                    Top reason
                  </p>
                  <p className="text-sm text-gray-300">
                    {detailSupplier.top_reasons[0]?.description ?? "No detailed risk signal available"}
                  </p>
                </section>

                <section>
                  <p className="mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500">
                    Delay score
                  </p>
                  <p className="text-sm text-white">
                    {Math.round(detailSupplier.factor_scores["Delay History"] ?? 0)} / 100
                  </p>
                </section>

                <section>
                  <p className="mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500">
                    Risk factors
                  </p>
                  <div className="space-y-2">
                    {detailSupplier.top_reasons.length > 0 ? (
                      detailSupplier.top_reasons.map((reason) => (
                        <div
                          key={`${reason.factor_name}-${reason.description}`}
                          className="flex gap-2 text-sm text-gray-300"
                        >
                          <span className="mt-1 inline-block h-1.5 w-1.5 rounded-full bg-red-400" />
                          <span>{reason.description}</span>
                        </div>
                      ))
                    ) : (
                      <p className="italic text-gray-500">No specific risk factors identified</p>
                    )}
                  </div>
                </section>

                <section>
                  <p className="mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500">
                    Dependent SKUs
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {dependentSkus.length > 0 ? (
                      dependentSkus.map((sku) => (
                        <span
                          key={sku.sku_id}
                          className="rounded-full border border-white/10 bg-gray-900 px-3 py-1 text-xs text-gray-300"
                        >
                          {sku.sku_name}
                        </span>
                      ))
                    ) : (
                      <p className="text-sm text-gray-500">
                        No active reorder recommendations for this supplier
                      </p>
                    )}
                  </div>
                </section>

                <section>
                  <p className="mb-3 border-b border-white/10 pb-1 text-xs uppercase tracking-wider text-gray-500">
                    Supplier metadata
                  </p>
                  <div className="grid gap-x-6 gap-y-3 sm:grid-cols-[140px_minmax(0,1fr)]">
                    <p className="text-xs text-gray-500">Primary contact</p>
                    <p className="text-sm text-white">Not on record</p>
                    <p className="text-xs text-gray-500">Annual spend</p>
                    <p className="text-sm text-white">Not on record</p>
                    <p className="text-xs text-gray-500">On-time delivery</p>
                    <p className="text-sm text-white">Not on record</p>
                    <p className="text-xs text-gray-500">Supplier ID</p>
                    <p className="text-sm text-white">{detailSupplier.supplier_id}</p>
                  </div>
                </section>

                {detailSupplier.alternate_supplier ? (
                  <section className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-4">
                    <p className="text-xs uppercase tracking-wider text-amber-300">
                      Recommended alternate supplier
                    </p>
                    <p className="mt-2 font-medium text-white">
                      {detailSupplier.alternate_supplier.supplier_name}
                    </p>
                    <div className="mt-2">
                      <UrgencyBadge tier={detailSupplier.alternate_supplier.risk_tier || "Low"} />
                    </div>
                    {detailSupplier.alternate_supplier.note ? (
                      <p className="mt-2 text-sm text-gray-400">
                        {detailSupplier.alternate_supplier.note}
                      </p>
                    ) : null}
                    <p className="mt-3 text-xs text-gray-500">
                      This is a system recommendation only. No automated action has been taken.
                    </p>
                  </section>
                ) : null}

                {detailSupplier.data_warning ? (
                  <p className="text-sm text-amber-300">Warning: {detailSupplier.data_warning}</p>
                ) : null}
              </div>
            )}
          </aside>
        </div>
      ) : null}
    </div>
  );
}
