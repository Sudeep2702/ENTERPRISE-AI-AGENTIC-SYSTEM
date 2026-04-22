"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, X } from "lucide-react";

import { FactorProgressBar } from "@/components/supplier-risk/FactorProgressBar";
import { RiskTrendSparkline } from "@/components/supplier-risk/RiskTrendSparkline";
import { RiskTierBadge, getRiskTierColor } from "@/lib/riskTierColors";
import type { SupplierRiskScore } from "@/types/supplierRisk";

type SupplierDrawerProps = {
  isOpen: boolean;
  supplierId: string | null;
  supplier: SupplierRiskScore | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
  onRetry: () => void;
};

const FACTOR_WEIGHTS: Record<string, number> = {
  "Delay History": 0.35,
  "Geopolitical Risk": 0.2,
  "Weather Risk": 0.15,
  "News Sentiment": 0.15,
  "Manual Flags": 0.15,
};

const FACTOR_ORDER = ["Delay History", "Geopolitical Risk", "Weather Risk", "News Sentiment", "Manual Flags"];

export function SupplierDrawer({
  isOpen,
  supplierId,
  supplier,
  loading,
  error,
  onClose,
  onRetry,
}: SupplierDrawerProps) {
  const [showAllSkus, setShowAllSkus] = useState(false);

  useEffect(() => {
    if (!isOpen) {
      return undefined;
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [isOpen, onClose]);

  useEffect(() => {
    setShowAllSkus(false);
  }, [supplierId]);

  const highestContribution = useMemo(() => {
    if (!supplier || supplier.top_reasons.length === 0) {
      return null;
    }

    return Math.max(...supplier.top_reasons.map((reason) => reason.contribution));
  }, [supplier]);

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <aside
        className="h-full w-full max-w-[440px] overflow-y-auto border-l border-white/10 bg-background shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-start justify-between border-b border-white/10 bg-background/95 px-6 py-5 backdrop-blur">
          <div>
            <p className="text-sm text-gray-500">Supplier detail</p>
            <h2 className="mt-1 text-lg font-semibold text-white">{supplier?.supplier_name ?? supplierId ?? "Supplier"}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full border border-white/10 p-2 text-gray-400 transition-colors hover:bg-white/5"
            aria-label="Close supplier detail drawer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-6 p-6">
          {loading ? (
            <div className="space-y-4">
              {Array.from({ length: 7 }).map((_, index) => (
                <div key={index} className="h-24 animate-pulse rounded-xl bg-white/10" />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-6">
              <p className="text-sm text-red-300">Failed to load supplier details. Please try again.</p>
              <button
                type="button"
                onClick={onRetry}
                className="mt-4 rounded-lg border border-white/10 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5"
              >
                Retry
              </button>
            </div>
          ) : supplier ? (
            <>
              <section className="rounded-xl border border-white/10 bg-white/5 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-2xl font-semibold text-white">{supplier.supplier_name}</h3>
                      <RiskTierBadge tier={supplier.risk_tier} size="md" />
                    </div>
                    <p className="mt-2 text-sm text-gray-400">
                      {supplier.country} • {supplier.region}
                    </p>
                  </div>
                </div>
              </section>

              <section className="rounded-xl border border-white/10 bg-white/5 p-5">
                <p className="text-sm text-gray-500">Risk Score</p>
                <p className="mt-2 text-4xl font-semibold" style={{ color: getRiskTierColor(supplier.risk_tier).hex }}>
                  {supplier.final_score.toFixed(1)} / 100
                </p>
                <p className="mt-2 text-sm" style={{ color: getRiskTierColor(supplier.risk_tier).hex }}>
                  {supplier.risk_tier}
                </p>
              </section>

              {supplier.active_flag_event_id ? (
                <section className="rounded-xl border border-red-500/20 bg-red-500/10 p-4">
                  <div className="flex items-start gap-3">
                    <AlertTriangle className="mt-0.5 h-4 w-4 text-red-300" />
                    <div>
                      <p className="text-sm font-medium text-red-200">Active risk event flagged by operations team</p>
                      <p className="mt-1 text-xs text-red-300/80">{supplier.active_flag_event_id}</p>
                    </div>
                  </div>
                </section>
              ) : null}

              <section className="space-y-4 rounded-xl border border-white/10 bg-white/5 p-5">
                <div>
                  <p className="font-semibold text-white">Risk Factor Breakdown</p>
                  <p className="mt-1 text-sm text-gray-400">All factor scores with deterministic weighted contribution.</p>
                </div>
                {FACTOR_ORDER.map((factorName) => {
                  const score = supplier.factor_scores[factorName] ?? 0;
                  const contribution = score * (FACTOR_WEIGHTS[factorName] ?? 0);

                  return (
                    <FactorProgressBar
                      key={factorName}
                      factorName={factorName}
                      score={score}
                      tier={supplier.risk_tier}
                      contribution={contribution}
                    />
                  );
                })}
              </section>

              <section className="space-y-4 rounded-xl border border-white/10 bg-white/5 p-5">
                <div>
                  <p className="font-semibold text-white">Why This Score</p>
                  <p className="mt-1 text-sm text-gray-400">Top three structured drivers behind the current supplier risk score.</p>
                </div>
                {supplier.top_reasons.slice(0, 3).map((reason) => (
                  <div
                    key={`${reason.factor_name}-${reason.description}`}
                    className="rounded-xl border bg-background/60 p-4"
                    style={{
                      borderColor:
                        highestContribution !== null && reason.contribution === highestContribution
                          ? `${getRiskTierColor(supplier.risk_tier).hex}66`
                          : undefined,
                    }}
                  >
                    <div className="mb-2 flex items-center justify-between gap-3">
                      <p className="text-xs font-semibold uppercase tracking-wide text-gray-400">{reason.factor_name}</p>
                      <span className="text-sm font-medium text-white">+{reason.contribution.toFixed(1)} pts</span>
                    </div>
                    <p className="text-sm leading-6 text-gray-300">{reason.description}</p>
                  </div>
                ))}
              </section>

              <RiskTrendSparkline supplierId={supplier.supplier_id} tier={supplier.risk_tier} finalScore={supplier.final_score} />

              <section className="space-y-4 rounded-xl border border-white/10 bg-white/5 p-5">
                <div>
                  <p className="font-semibold text-white">SKUs Supplied by This Supplier</p>
                  <p className="mt-1 text-sm text-gray-400">Current SKU relationships derived from the inventory recommendation context.</p>
                </div>
                {supplier.skus_supplied && supplier.skus_supplied.length > 0 ? (
                  <>
                    <div className="space-y-3">
                      {(showAllSkus ? supplier.skus_supplied : supplier.skus_supplied.slice(0, 5)).map((sku) => (
                        <div key={sku.sku_id} className="rounded-lg border border-white/10 bg-background/60 px-3 py-3">
                          <p className="text-sm font-medium text-white">{sku.sku_id}</p>
                          <p className="mt-1 text-sm text-gray-400">{sku.sku_name}</p>
                        </div>
                      ))}
                    </div>
                    {supplier.skus_supplied.length > 5 ? (
                      <button
                        type="button"
                        onClick={() => setShowAllSkus((current) => !current)}
                        className="text-sm text-primary transition-colors hover:text-primary/80"
                      >
                        {showAllSkus ? "Show fewer SKUs" : `+${supplier.skus_supplied.length - 5} more`}
                      </button>
                    ) : null}
                  </>
                ) : (
                  <p className="text-sm text-gray-400">SKU data unavailable for this supplier</p>
                )}
              </section>

              {supplier.risk_tier === "Critical" ? (
                <section className="rounded-xl border border-orange-500/30 bg-orange-500/10 p-5">
                  <p className="font-semibold text-white">Recommended Alternate Supplier</p>
                  {supplier.alternate_supplier ? (
                    <>
                      <div className="mt-3 flex items-center gap-2">
                        <p className="text-sm font-medium text-white">{supplier.alternate_supplier.supplier_name}</p>
                        <RiskTierBadge tier={supplier.alternate_supplier.risk_tier} />
                      </div>
                      {supplier.alternate_supplier.note ? (
                        <p className="mt-2 text-sm text-gray-200">{supplier.alternate_supplier.note}</p>
                      ) : null}
                      <p className="mt-3 text-xs text-gray-300">
                        This is a system recommendation only. No automated action has been taken.
                      </p>
                    </>
                  ) : (
                    <p className="mt-3 text-sm text-gray-200">
                      No viable alternate supplier identified in current supplier master. Manual sourcing review recommended.
                    </p>
                  )}
                </section>
              ) : null}

              {supplier.data_warning ? (
                <section className="rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-gray-400">
                  ⚠ {supplier.data_warning}
                </section>
              ) : null}
            </>
          ) : (
            <div className="rounded-xl border border-white/10 bg-white/5 p-6 text-sm text-gray-400">
              No supplier data is available for the selected drawer item.
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
