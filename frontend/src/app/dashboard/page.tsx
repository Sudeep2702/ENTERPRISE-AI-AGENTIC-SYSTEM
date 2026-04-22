"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { BrainCircuit, Check, Clock3, RefreshCcw, ShieldAlert, Users, X } from "lucide-react";

import { ExplainButton } from "@/components/decisions/ExplainButton";
import { useAuditTrail, type AuditEntry } from "@/hooks/useAuditTrail";
import { useDashboardKPIs } from "@/hooks/useDashboardKPIs";
import { useDecisions } from "@/hooks/useDecisions";
import {
  EmptyState,
  formatCost,
  formatDate,
  formatDatetime,
  formatRelativeTime,
  LoadingSkeleton,
  PageHeader,
  StatCard,
  URGENCY_CONFIG,
  UrgencyBadge,
} from "@/lib/ux";

type ToastType = "success" | "error";

type ToastMessage = {
  id: string;
  message: string;
  type: ToastType;
};

type SupplierRiskRow = {
  supplier_id: string;
  supplier_name: string;
  country?: string;
  final_score: number;
  risk_tier: string;
  generated_at?: string;
};

type SupplierRiskResponse = {
  suppliers: SupplierRiskRow[];
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

function iconClasses(type: ToastType) {
  return type === "success" ? "border-l-green-500" : "border-l-red-500";
}

function actorBadgeClasses(actor: AuditEntry["actor"]) {
  return actor === "Manager"
    ? "border border-blue-500/30 bg-blue-500/20 text-blue-400"
    : "border border-purple-500/30 bg-purple-500/20 text-purple-400";
}

function actionBadgeClasses(action: AuditEntry["action"]) {
  if (action === "approved") {
    return "border border-green-500/30 bg-green-500/20 text-green-400";
  }
  if (action === "rejected") {
    return "border border-red-500/30 bg-red-500/20 text-red-400";
  }
  return "border border-white/10 bg-white/5 text-gray-400";
}

function StatShell({ label }: { label: string }) {
  return (
    <div className="rounded-lg bg-gray-800 p-4">
      <p className="mb-1 text-xs uppercase tracking-wide text-gray-500">{label}</p>
      <div className="h-8 w-20 animate-pulse rounded bg-white/10" />
    </div>
  );
}

export default function DashboardPage() {
  const supplierMetrics = useDashboardKPIs();
  const {
    decisions,
    loading,
    error,
    approveCard,
    rejectCard,
    pendingCount,
    todayCount,
    refresh,
  } = useDecisions();
  const { entries, addEntry } = useAuditTrail(decisions);

  const [inFlightCardIds, setInFlightCardIds] = useState<Set<string>>(new Set());
  const [cardErrors, setCardErrors] = useState<Record<string, string | undefined>>({});
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [expandedCards, setExpandedCards] = useState<Record<string, boolean>>({});
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [riskRows, setRiskRows] = useState<SupplierRiskRow[]>([]);
  const [riskLoading, setRiskLoading] = useState(true);
  const [riskError, setRiskError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadRiskRows() {
      setRiskLoading(true);
      setRiskError(null);

      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/supplier-risk`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error("Unable to load data - please refresh");
        }

        const payload = (await response.json()) as SupplierRiskResponse;
        setRiskRows(payload.suppliers);
      } catch (caughtError) {
        if (controller.signal.aborted) {
          return;
        }
        const message = caughtError instanceof Error ? caughtError.message : "Unable to load data - please refresh";
        setRiskError(message);
        setRiskRows([]);
      } finally {
        if (!controller.signal.aborted) {
          setRiskLoading(false);
        }
      }
    }

    void loadRiskRows();
    return () => controller.abort();
  }, []);

  const sortedDecisions = useMemo(() => {
    return [...decisions].sort((left, right) => new Date(right.generated_at).getTime() - new Date(left.generated_at).getTime());
  }, [decisions]);

  const riskSuppliers = useMemo(() => {
    return riskRows
      .filter((supplier) => supplier.risk_tier === "Critical" || supplier.risk_tier === "Elevated" || supplier.risk_tier === "High")
      .sort((left, right) => right.final_score - left.final_score)
      .slice(0, 6);
  }, [riskRows]);

  const auditEntries = useMemo(() => entries.slice(0, 20), [entries]);
  const lastUpdated = sortedDecisions[0]?.generated_at ?? new Date().toISOString();

  const addToast = useCallback((type: ToastType, message: string) => {
    const id = crypto.randomUUID();
    setToasts((current) => [...current, { id, message, type }]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((toast) => toast.id !== id));
    }, 4000);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const handleRefresh = useCallback(() => {
    setIsRefreshing(true);
    refresh();
    window.setTimeout(() => setIsRefreshing(false), 1000);
  }, [refresh]);

  const handleDecisionAction = useCallback(
    async (cardId: string, action: "approve" | "reject") => {
      const decision = decisions.find((item) => item.card_id === cardId);
      if (!decision) {
        addToast("error", "Action failed - please try again");
        return;
      }

      setCardErrors((current) => ({ ...current, [cardId]: undefined }));
      setInFlightCardIds((current) => new Set(current).add(cardId));

      try {
        if (action === "approve") {
          await approveCard(cardId);
        } else {
          await rejectCard(cardId, "Rejected from command centre");
        }

        addEntry({
          id: crypto.randomUUID(),
          timestamp: new Date().toISOString(),
          action: action === "approve" ? "approved" : "rejected",
          card_id: cardId,
          sku_name: decision.sku_name,
          urgency_tier: decision.operational_impact.urgency_tier,
          actor: "Manager",
          cost: decision.financial_impact.estimated_reorder_cost,
          supplier_name: decision.sku_name,
        });

        addToast(
          "success",
          action === "approve"
            ? `Reorder approved for ${decision.sku_name}`
            : `Decision rejected for ${decision.sku_name}`,
        );
      } catch (caughtError) {
        const message = caughtError instanceof Error ? caughtError.message : "Action failed - please try again";
        setCardErrors((current) => ({ ...current, [cardId]: message }));
        addToast("error", "Action failed - please try again");
      } finally {
        setInFlightCardIds((current) => {
          const next = new Set(current);
          next.delete(cardId);
          return next;
        });
      }
    },
    [addEntry, addToast, approveCard, decisions, rejectCard],
  );

  const exportAuditTrail = useCallback(() => {
    const header = ["Timestamp", "Actor", "Action", "SKU", "Urgency", "Value"];
    const rows = auditEntries.map((entry) => [
      formatDatetime(entry.timestamp),
      entry.actor,
      entry.action,
      entry.sku_name,
      entry.urgency_tier,
      formatCost(entry.cost),
    ]);

    const csv = [header, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","))
      .join("\n");

    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `sentinel-audit-${new Date().toISOString().slice(0, 10)}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }, [auditEntries]);

  const dashboardLoading = loading || supplierMetrics.loading;

  return (
    <div className="relative space-y-6">
      <PageHeader
        title="Supply chain command centre"
        subtitle="Real-time visibility across inventory, suppliers, and AI decisions"
        lastUpdated={lastUpdated}
        actions={
          <button
            type="button"
            onClick={handleRefresh}
            className="flex items-center gap-2 rounded-lg border border-white/20 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-white/5"
          >
            <RefreshCcw className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        }
      />

      <div className="pointer-events-none absolute right-0 top-0 z-20 flex w-full max-w-sm flex-col gap-3">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`pointer-events-auto rounded-lg border border-white/10 bg-gray-800 px-4 py-3 text-sm text-white shadow-lg border-l-4 ${iconClasses(toast.type)}`}
          >
            <div className="flex items-start justify-between gap-3">
              <p>{toast.message}</p>
              <button
                type="button"
                onClick={() => dismissToast(toast.id)}
                aria-label="Dismiss notification"
                className="text-gray-400 transition-colors hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {supplierMetrics.error ? (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
          {supplierMetrics.error}
        </div>
      ) : null}

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        {dashboardLoading ? (
          <>
            <StatShell label="Pending approvals" />
            <StatShell label="AI decisions today" />
            <StatShell label="Supply chain health" />
            <StatShell label="Active risk events" />
            <StatShell label="Suppliers monitored" />
          </>
        ) : (
          <>
            <StatCard label="Pending approvals" value={pendingCount.toLocaleString()} sub="Awaiting manager review" accent="amber" />
            <StatCard label="AI decisions today" value={todayCount.toLocaleString()} sub="Generated on today's run" accent="blue" />
            <StatCard
              label="Supply chain health"
              value={supplierMetrics.healthScore.toLocaleString()}
              sub={supplierMetrics.healthScore >= 80 ? "Healthy network" : "Requires attention"}
              accent={supplierMetrics.healthScore >= 80 ? "green" : supplierMetrics.healthScore >= 50 ? "amber" : "red"}
            />
            <StatCard label="Active risk events" value={supplierMetrics.activeRiskEvents.toLocaleString()} sub="Suppliers needing attention" accent="red" />
            <StatCard label="Suppliers monitored" value={supplierMetrics.suppliersMonitored.toLocaleString()} sub="Live supplier scoring coverage" accent="white" />
          </>
        )}
      </section>

      <section className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="rounded-xl border border-white/10 bg-gray-800 p-5">
          <div className="mb-4">
            <h2 className="text-base font-medium text-white">Supplier risk watchlist</h2>
            <p className="mt-1 text-sm text-gray-400">Suppliers requiring immediate attention</p>
          </div>

          {riskLoading ? (
            <LoadingSkeleton rows={5} />
          ) : riskError ? (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              Unable to load data - please refresh
            </div>
          ) : riskSuppliers.length === 0 ? (
            <EmptyState
              icon="check"
              title="All suppliers healthy"
              subtitle="No suppliers are currently flagged as High or Critical risk."
            />
          ) : (
            <div className="space-y-3">
              {riskSuppliers.map((supplier) => (
                <div
                  key={supplier.supplier_id}
                  className={`rounded-lg border border-white/10 bg-gray-900 px-4 py-3 ${resolveRiskBorder(supplier.risk_tier)}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-white">{supplier.supplier_name}</p>
                      {supplier.country ? <p className="mt-1 text-xs text-gray-500">{supplier.country}</p> : null}
                    </div>
                    <UrgencyBadge tier={normalizeRiskTier(supplier.risk_tier)} />
                  </div>
                  <p className="mt-3 text-sm text-gray-400">Score: {Math.round(supplier.final_score)}/100</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-white/10 bg-gray-800 p-5">
          <div className="mb-4">
            <h2 className="text-base font-medium text-white">AI decision queue</h2>
            <p className="mt-1 text-sm text-gray-400">Manager-ready recommendations from the forecasting, inventory, and supplier agents</p>
          </div>

          {loading ? (
            <LoadingSkeleton rows={6} />
          ) : error ? (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              Unable to load data - please refresh
            </div>
          ) : sortedDecisions.length === 0 ? (
            <EmptyState
              icon="inbox"
              title="No active decisions"
              subtitle="The AI agents have no pending recommendations right now."
            />
          ) : (
            <div className="space-y-4">
              {sortedDecisions.slice(0, 6).map((decision) => {
                const inFlight = inFlightCardIds.has(decision.card_id);
                const isExpanded = expandedCards[decision.card_id] ?? false;
                const status = decision.status;

                return (
                  <div key={decision.card_id} className="rounded-xl border border-white/10 bg-gray-900 p-4">
                    <div className="flex items-start justify-between gap-4">
                      <div className="min-w-0">
                        <h3 className="truncate font-medium text-white">{decision.sku_name}</h3>
                        <p className="mt-1 text-sm text-gray-400">{decision.recommended_action}</p>
                      </div>
                      <UrgencyBadge tier={decision.operational_impact.urgency_tier} />
                    </div>

                    <div className="mt-3 flex items-center justify-between gap-3 text-sm">
                      <p className="text-gray-300">
                        {decision.operational_impact.days_until_stockout.toLocaleString()} days to stockout · {formatCost(decision.financial_impact.estimated_reorder_cost)}
                      </p>
                      <span className="text-gray-500">{formatRelativeTime(decision.generated_at)}</span>
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        setExpandedCards((current) => ({
                          ...current,
                          [decision.card_id]: !isExpanded,
                        }))
                      }
                      className="mt-3 text-xs font-medium text-blue-400"
                    >
                      {isExpanded ? "Hide reasoning ↑" : "View AI reasoning ↓"}
                    </button>

                    {isExpanded ? (
                      <div className="mt-2 rounded-lg bg-gray-800 p-3 text-sm text-gray-400">{decision.recommendation_detail}</div>
                    ) : null}

                    {status === "pending" ? (
                      <div className="mt-4 flex flex-wrap items-center gap-3">
                        <button
                          type="button"
                          onClick={() => void handleDecisionAction(decision.card_id, "approve")}
                          disabled={inFlight}
                          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-70"
                        >
                          {inFlight ? <RefreshCcw className="h-4 w-4 animate-spin" /> : null}
                          <span>Approve — {formatCost(decision.financial_impact.estimated_reorder_cost)}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDecisionAction(decision.card_id, "reject")}
                          disabled={inFlight}
                          className="rounded-lg border border-white/20 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-70"
                        >
                          Reject
                        </button>
                        <ExplainButton cardId={decision.card_id} isSimulated={false} />
                      </div>
                    ) : (
                      <div className="mt-4 flex flex-wrap items-center gap-3">
                        {status === "approved" ? (
                          <span className="inline-flex items-center gap-2 rounded-full border border-green-500/30 bg-green-500/20 px-3 py-1 text-sm text-green-400">
                            <Check className="h-4 w-4" />
                            Approved
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-2 rounded-full border border-red-500/30 bg-red-500/20 px-3 py-1 text-sm text-red-400">
                            <X className="h-4 w-4" />
                            Rejected
                          </span>
                        )}
                        <ExplainButton cardId={decision.card_id} isSimulated={false} />
                      </div>
                    )}

                    {cardErrors[decision.card_id] ? (
                      <p className="mt-2 text-sm text-red-400">{cardErrors[decision.card_id]}</p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>

      <section className="rounded-xl border border-white/10 bg-gray-800 p-5">
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-medium text-white">
              <Clock3 className="h-4 w-4" />
              Audit trail
            </h2>
            <p className="mt-1 text-sm text-gray-500">All agent actions and manager decisions this session</p>
          </div>
          <button
            type="button"
            onClick={exportAuditTrail}
            className="flex items-center gap-2 rounded-lg border border-white/20 px-3 py-1.5 text-sm text-gray-300 transition-colors hover:bg-white/5"
          >
            <Clock3 className="h-4 w-4" />
            <span>Export session log</span>
          </button>
        </div>

        {auditEntries.length === 0 ? (
          <EmptyState icon="inbox" title="No session activity yet" subtitle="Agent events and manager decisions will appear here." />
        ) : (
          <div className="overflow-hidden rounded-xl border border-white/10">
            <div className="grid grid-cols-[150px_110px_110px_minmax(0,1fr)_100px_120px] gap-3 bg-gray-900 px-4 py-3 text-xs uppercase tracking-wider text-gray-500">
              <span className="border-b border-white/10 pb-2">Timestamp</span>
              <span className="border-b border-white/10 pb-2">Actor</span>
              <span className="border-b border-white/10 pb-2">Action</span>
              <span className="border-b border-white/10 pb-2">SKU</span>
              <span className="border-b border-white/10 pb-2">Urgency</span>
              <span className="border-b border-white/10 pb-2 text-right">Value</span>
            </div>
            {auditEntries.map((entry, index) => (
              <div
                key={entry.id}
                className={`grid grid-cols-[150px_110px_110px_minmax(0,1fr)_100px_120px] gap-3 px-4 py-3 transition-colors hover:bg-white/5 ${index % 2 === 0 ? "bg-gray-900" : "bg-gray-800/50"}`}
              >
                <span className="min-w-[120px] font-mono text-xs text-gray-500">{formatDatetime(entry.timestamp)}</span>
                <span className={`inline-flex w-fit items-center rounded-full px-2 py-0.5 text-xs font-medium ${actorBadgeClasses(entry.actor)}`}>
                  {entry.actor}
                </span>
                <span className={`inline-flex w-fit items-center rounded-full px-2 py-0.5 text-xs font-medium ${actionBadgeClasses(entry.action)}`}>
                  {entry.action}
                </span>
                <span className="truncate text-sm text-white">{entry.sku_name}</span>
                <UrgencyBadge tier={entry.urgency_tier} />
                <span className="text-right text-sm text-gray-400">{formatCost(entry.cost)}</span>
              </div>
            ))}
          </div>
        )}

        <p className="mt-3 text-xs text-gray-600">Session audit only - decisions persist in backend.</p>
      </section>
    </div>
  );
}

function normalizeRiskTier(tier: string): string {
  if (tier === "Elevated") {
    return "High";
  }

  return tier in URGENCY_CONFIG ? tier : "Low";
}

function resolveRiskBorder(tier: string): string {
  const normalizedTier = normalizeRiskTier(tier) as keyof typeof URGENCY_CONFIG;
  return `border-l-4 ${URGENCY_CONFIG[normalizedTier].border}`;
}
