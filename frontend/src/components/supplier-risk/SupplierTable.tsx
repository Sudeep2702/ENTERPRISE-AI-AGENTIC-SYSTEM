"use client";

import { AlertTriangle, ArrowDown, ArrowUp } from "lucide-react";

import { RiskTierBadge } from "@/lib/riskTierColors";
import { cn } from "@/lib/utils";
import type { SupplierRiskScore } from "@/types/supplierRisk";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export type SupplierSortKey =
  | "supplier_name"
  | "region"
  | "final_score"
  | "risk_tier"
  | "top_reason"
  | "delay_rate"
  | "active_flag_event_id"
  | "sku_count"
  | "generated_at";

type SupplierTableProps = {
  suppliers: SupplierRiskScore[];
  loading: boolean;
  error: string | null;
  sortKey: SupplierSortKey;
  sortDirection: "asc" | "desc";
  onSortChange: (key: SupplierSortKey) => void;
  onOpenSupplier: (supplierId: string) => void;
  onRetry: () => void;
  onResetFilters: () => void;
};

const COUNTRY_CODES: Record<string, string> = {
  Canada: "CA",
  China: "CN",
  "Czech Republic": "CZ",
  Denmark: "DK",
  Finland: "FI",
  France: "FR",
  Germany: "DE",
  India: "IN",
  Indonesia: "ID",
  Italy: "IT",
  Japan: "JP",
  Malaysia: "MY",
  Mexico: "MX",
  Netherlands: "NL",
  Philippines: "PH",
  Poland: "PL",
  Singapore: "SG",
  Spain: "ES",
  "South Korea": "KR",
  Switzerland: "CH",
  Taiwan: "TW",
  Thailand: "TH",
  "United States": "US",
  Vietnam: "VN",
};

function countryLabel(country: string) {
  const code = COUNTRY_CODES[country];
  return code ?? country.slice(0, 2).toUpperCase();
}

function getDelayRateLabel(supplier: SupplierRiskScore) {
  const delayScore = supplier.factor_scores["Delay History"] ?? 0;
  const delayRate = Math.round(delayScore);
  return delayScore > 0 ? `${delayRate}%` : `Delay Score ${delayRate}`;
}

function sortArrow(isActive: boolean, direction: "asc" | "desc") {
  if (!isActive) {
    return null;
  }

  return direction === "asc" ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />;
}

export function SupplierTable({
  suppliers,
  loading,
  error,
  sortKey,
  sortDirection,
  onSortChange,
  onOpenSupplier,
  onRetry,
  onResetFilters,
}: SupplierTableProps) {
  if (loading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="h-16 animate-pulse rounded-xl bg-white/10" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-6">
        <p className="text-sm text-red-300">Failed to load supplier data</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg border border-white/10 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5"
        >
          Retry
        </button>
      </div>
    );
  }

  if (suppliers.length === 0) {
    return (
      <div className="rounded-xl border border-white/10 bg-white/5 p-6">
        <p className="text-sm text-gray-300">No suppliers match your current filters</p>
        <button
          type="button"
          onClick={onResetFilters}
          className="mt-4 rounded-lg border border-white/10 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5"
        >
          Reset filters
        </button>
      </div>
    );
  }

  return (
    <div className="max-h-[calc(100vh-18rem)] overflow-y-auto rounded-xl border border-white/10">
      <Table>
        <TableHeader className="sticky top-0 z-10 bg-card [&_tr]:border-white/10">
          <TableRow className="hover:bg-card">
            {[
              ["Supplier Name", "supplier_name"],
              ["Region", "region"],
              ["Risk Score", "final_score"],
              ["Risk Tier", "risk_tier"],
              ["Top Reason", "top_reason"],
              ["Delay Rate", "delay_rate"],
              ["Active Flag", "active_flag_event_id"],
              ["SKUs Supplied", "sku_count"],
              ["Last Updated", "generated_at"],
            ].map(([label, key]) => (
              <TableHead key={key}>
                <button
                  type="button"
                  onClick={() => onSortChange(key as SupplierSortKey)}
                  className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-400"
                >
                  <span>{label}</span>
                  {sortArrow(sortKey === key, sortDirection)}
                </button>
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {suppliers.map((supplier) => {
            const skuPreview = supplier.skus_supplied?.slice(0, 3) ?? [];
            const remainingSkuCount = Math.max((supplier.skus_supplied?.length ?? 0) - skuPreview.length, 0);

            return (
              <TableRow
                key={supplier.supplier_id}
                tabIndex={0}
                role="button"
                onClick={() => onOpenSupplier(supplier.supplier_id)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onOpenSupplier(supplier.supplier_id);
                  }
                }}
                className="cursor-pointer border-white/10 transition-colors hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >
                <TableCell>
                  <div>
                    <p className="font-semibold text-white">{supplier.supplier_name}</p>
                    <p className="mt-1 text-xs text-gray-500">{countryLabel(supplier.country)}</p>
                  </div>
                </TableCell>
                <TableCell className="text-sm text-gray-300">{supplier.region}</TableCell>
                <TableCell>
                  <span className={cn("font-semibold", supplier.risk_tier === "Critical" ? "text-red-400" : supplier.risk_tier === "Elevated" ? "text-orange-400" : supplier.risk_tier === "Guarded" ? "text-yellow-400" : "text-green-400")}>
                    {supplier.final_score.toFixed(1)}
                  </span>
                </TableCell>
                <TableCell>
                  <RiskTierBadge tier={supplier.risk_tier} />
                </TableCell>
                <TableCell className="max-w-[240px]">
                  <p className="overflow-hidden text-ellipsis whitespace-nowrap text-sm text-gray-400">
                    {supplier.top_reasons[0]?.description ?? "No active reason available."}
                  </p>
                </TableCell>
                <TableCell className="text-sm text-gray-300">{getDelayRateLabel(supplier)}</TableCell>
                <TableCell>
                  {supplier.active_flag_event_id ? (
                    <span title="Active risk event flagged" className="inline-flex text-red-400">
                      <AlertTriangle className="h-4 w-4" />
                    </span>
                  ) : (
                    <span className="text-gray-500">—</span>
                  )}
                </TableCell>
                <TableCell>
                  {supplier.skus_supplied && supplier.skus_supplied.length > 0 ? (
                    <div className="text-sm text-gray-300">
                      <p>{skuPreview.map((sku) => sku.sku_id).join(", ")}</p>
                      {remainingSkuCount > 0 ? <p className="text-xs text-gray-500">+{remainingSkuCount} more</p> : null}
                    </div>
                  ) : (
                    <span className="text-gray-500">—</span>
                  )}
                </TableCell>
                <TableCell className="text-sm text-gray-400">
                  {new Date(supplier.generated_at).toLocaleString("en-GB", {
                    day: "2-digit",
                    month: "short",
                    year: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}
