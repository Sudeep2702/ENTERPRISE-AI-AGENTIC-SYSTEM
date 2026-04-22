"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Search } from "lucide-react";

import { ConfirmApproveDialog } from "@/components/decisions/ConfirmApproveDialog";
import { ConfirmRejectDialog } from "@/components/decisions/ConfirmRejectDialog";
import { DecisionCardItem } from "@/components/decisions/DecisionCardItem";
import { DecisionDetailWorkspace } from "@/components/decisions/DecisionDetailWorkspace";
import { ExplainButton } from "@/components/decisions/ExplainButton";
import { PageHeader } from "@/components/ui/PageHeader";
import { cn } from "@/lib/utils";
import type { DecisionCard, DecisionCardStatus, DecisionStatus, OrchestratorResult, WorkflowHistoryEntry } from "@/types/decisionCard";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

function normalizeStatus(state: string): DecisionStatus {
  if (state === "approved" || state === "rejected") {
    return state;
  }
  return "pending";
}

function sortCards(cards: DecisionCard[], sortKey: "priority" | "confidence" | "newest") {
  return [...cards].sort((left, right) => {
    if (sortKey === "confidence") {
      return right.confidence_score - left.confidence_score;
    }

    if (sortKey === "newest") {
      return new Date(right.generated_at).getTime() - new Date(left.generated_at).getTime();
    }

    return right.priority_score - left.priority_score;
  });
}

function mapHistoryEntry(entry: Record<string, unknown>): WorkflowHistoryEntry {
  return {
    action: String(entry.action ?? "created"),
    timestamp: String(entry.timestamp ?? ""),
    user: String(entry.user_id ?? "system"),
    reason: typeof entry.reason === "string" ? entry.reason : null,
  };
}

function urgencyFilterClasses(filter: "All" | "Critical" | "High" | "Medium" | "Low", isActive: boolean): string {
  if (!isActive) {
    return "border-white/10 text-gray-400 hover:bg-white/5";
  }

  if (filter === "Critical") {
    return "border-red-500/30 bg-red-500/15 text-red-300";
  }
  if (filter === "High") {
    return "border-amber-500/30 bg-amber-500/15 text-amber-300";
  }
  if (filter === "Medium") {
    return "border-blue-500/30 bg-blue-500/15 text-blue-300";
  }
  if (filter === "Low") {
    return "border-green-500/30 bg-green-500/15 text-green-300";
  }

  return "border-white/20 bg-white/10 text-white";
}

function resolvedStatusTone(status: DecisionStatus): string {
  if (status === "approved") {
    return "border-green-500/25 bg-green-500/10 text-green-300";
  }

  if (status === "rejected") {
    return "border-red-500/25 bg-red-500/10 text-red-300";
  }

  return "border-white/10 bg-white/5 text-gray-300";
}

function DecisionsPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const selectedCardFromQuery = searchParams.get("card");

  const [cards, setCards] = useState<DecisionCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<"All" | "Pending" | "Approved" | "Rejected">("All");
  const [urgencyFilter, setUrgencyFilter] = useState<"All" | "Critical" | "High" | "Medium" | "Low">("All");
  const [sortKey, setSortKey] = useState<"priority" | "confidence" | "newest">("priority");
  const [searchQuery, setSearchQuery] = useState("");
  const [workspaceTab, setWorkspaceTab] = useState<"queue" | "review">("queue");
  const [selectedCardId, setSelectedCardId] = useState<string | null>(null);
  const [statusCache, setStatusCache] = useState<Record<string, DecisionCardStatus>>({});
  const [historyCache, setHistoryCache] = useState<Record<string, WorkflowHistoryEntry[]>>({});
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionInFlightCardId, setActionInFlightCardId] = useState<string | null>(null);
  const [showResolved, setShowResolved] = useState(false);
  const [approveDialogOpen, setApproveDialogOpen] = useState(false);
  const [rejectDialogOpen, setRejectDialogOpen] = useState(false);

  const loadCards = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/orchestrate/latest`);
      if (!response.ok) {
        throw new Error("Could not load decision cards.");
      }

      const payload = (await response.json()) as OrchestratorResult;
      // The orchestrator payload is the source list, but the approval workflow
      // owns the latest resolved state. Hydrate each card status client-side so
      // the list reflects the Day 10 workflow truth instead of stale cache data.
      const cardsWithStatuses = await Promise.all(
        payload.cards.map(async (card) => {
          try {
            const statusResponse = await fetch(`${API_BASE_URL}/api/v1/decision/${card.card_id}/status`);
            if (!statusResponse.ok) {
              return card;
            }

            const statusPayload = (await statusResponse.json()) as { current_state: string; updated_at?: string };
            return {
              ...card,
              status: normalizeStatus(statusPayload.current_state),
            };
          } catch {
            return card;
          }
        }),
      );

      setCards(cardsWithStatuses);
    } catch (caughtError) {
      const message = caughtError instanceof Error ? caughtError.message : "Could not load decision cards.";
      setCards([]);
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCards();
  }, [loadCards]);

  useEffect(() => {
    if (!cards.length) {
      return;
    }

    const nextSelected = selectedCardFromQuery && cards.some((card) => card.card_id === selectedCardFromQuery)
      ? selectedCardFromQuery
      : cards[0].card_id;

    setSelectedCardId(nextSelected);
  }, [cards, selectedCardFromQuery]);

  useEffect(() => {
    if (selectedCardFromQuery) {
      setWorkspaceTab("review");
    }
  }, [selectedCardFromQuery]);

  useEffect(() => {
    if (!selectedCardId || approveDialogOpen || rejectDialogOpen) {
      return undefined;
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSelectedCardId(null);
        router.replace("/decisions");
      }
    }

    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [approveDialogOpen, rejectDialogOpen, router, selectedCardId]);

  const selectedCard = cards.find((card) => card.card_id === selectedCardId) ?? null;

  useEffect(() => {
    setActionError(null);
  }, [selectedCardId]);

  const loadSelectedCardMeta = useCallback(
    async (cardId: string) => {
      setDetailLoading(true);
      setDetailError(null);

      try {
        const [statusResponse, historyResponse] = await Promise.all([
          fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/status`),
          fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/history`),
        ]);

        if (statusResponse.ok) {
          const statusPayload = (await statusResponse.json()) as { card_id: string; current_state: string; updated_at?: string };
          setStatusCache((current) => ({
            ...current,
            [cardId]: {
              card_id: cardId,
              status: normalizeStatus(statusPayload.current_state),
              updated_at: statusPayload.updated_at,
            },
          }));
        }

        if (historyResponse.ok) {
          const historyPayload = (await historyResponse.json()) as Array<Record<string, unknown>>;
          setHistoryCache((current) => ({
            ...current,
            [cardId]: historyPayload.map(mapHistoryEntry),
          }));
        } else {
          setHistoryCache((current) => ({
            ...current,
            [cardId]: [],
          }));
        }
      } catch {
        setDetailError("Unable to load workflow details for this decision card.");
      } finally {
        setDetailLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    if (!selectedCardId) {
      return;
    }

    void loadSelectedCardMeta(selectedCardId);
  }, [loadSelectedCardMeta, selectedCardId]);

  const filteredCards = useMemo(() => {
    // Filtering and sorting stay entirely client-side so the full workspace
    // feels instant once the latest orchestrator result has loaded.
    return sortCards(
      cards.filter((card) => {
        const effectiveStatus = statusCache[card.card_id]?.status ?? card.status;
        const matchesStatus =
          statusFilter === "All" ||
          (statusFilter === "Pending" && effectiveStatus === "pending") ||
          (statusFilter === "Approved" && effectiveStatus === "approved") ||
          (statusFilter === "Rejected" && effectiveStatus === "rejected");
        const matchesUrgency = urgencyFilter === "All" || card.operational_impact.urgency_tier === urgencyFilter;
        const searchValue = searchQuery.trim().toLowerCase();
        const matchesSearch =
          searchValue.length === 0 ||
          card.sku_name.toLowerCase().includes(searchValue) ||
          card.issue.toLowerCase().includes(searchValue) ||
          card.recommended_action.toLowerCase().includes(searchValue);

        return matchesStatus && matchesUrgency && matchesSearch;
      }),
      sortKey,
    );
  }, [cards, searchQuery, sortKey, statusCache, statusFilter, urgencyFilter]);

  const activeCards = filteredCards.filter((card) => (statusCache[card.card_id]?.status ?? card.status) === "pending");
  const resolvedCards = filteredCards.filter((card) => (statusCache[card.card_id]?.status ?? card.status) !== "pending");
  const averagePriority = filteredCards.length
    ? filteredCards.reduce((sum, card) => sum + card.priority_score, 0) / filteredCards.length
    : 0;

  function selectCard(cardId: string) {
    setSelectedCardId(cardId);
    setWorkspaceTab("review");
    router.replace(`/decisions?card=${encodeURIComponent(cardId)}`);
  }

  async function reconcileCardStatus(cardId: string) {
    const response = await fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/status`);
    if (!response.ok) {
      throw new Error("Unable to reconcile decision status.");
    }

    const payload = (await response.json()) as { card_id: string; current_state: string; updated_at?: string };
    const normalized = normalizeStatus(payload.current_state);

    setCards((currentCards) =>
      currentCards.map((card) => (card.card_id === cardId ? { ...card, status: normalized } : card)),
    );
    setStatusCache((current) => ({
      ...current,
      [cardId]: {
        card_id: cardId,
        status: normalized,
        updated_at: payload.updated_at,
      },
    }));

    await loadSelectedCardMeta(cardId);
  }

  async function applyAction(action: "approve" | "reject", reason?: string) {
    if (!selectedCard) {
      return;
    }

    const previousStatus = statusCache[selectedCard.card_id]?.status ?? selectedCard.status;
    const optimisticStatus: DecisionStatus = action === "approve" ? "approved" : "rejected";

    // Optimistically move the card immediately so the workspace feels responsive,
    // then reconcile against the workflow status endpoint to confirm the final state.
    setActionInFlightCardId(selectedCard.card_id);
    setActionError(null);
    setCards((currentCards) =>
      currentCards.map((card) => (card.card_id === selectedCard.card_id ? { ...card, status: optimisticStatus } : card)),
    );
    setStatusCache((current) => ({
      ...current,
      [selectedCard.card_id]: {
        card_id: selectedCard.card_id,
        status: optimisticStatus,
      },
    }));

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/decision/${selectedCard.card_id}/action`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          action,
          user_id: "decisions_pm",
          ...(action === "reject" ? { reason } : {}),
        }),
      });

      if (!response.ok) {
        throw new Error("Action failed. Please try again.");
      }

      await reconcileCardStatus(selectedCard.card_id);
    } catch {
      setCards((currentCards) =>
        currentCards.map((card) => (card.card_id === selectedCard.card_id ? { ...card, status: previousStatus } : card)),
      );
      setStatusCache((current) => ({
        ...current,
        [selectedCard.card_id]: {
          card_id: selectedCard.card_id,
          status: previousStatus,
        },
      }));
      setActionError("Action failed. Please try again.");
      setActionInFlightCardId(null);
      return;
    }

    setActionInFlightCardId(null);
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        eyebrow="Decision Review"
        title="Decision Cards"
        description="Review AI-generated supply chain recommendations, understand the supporting evidence, and move recommendations through approval workflow."
        meta="Day 14 decision workspace"
      />

      {error ? (
        <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">{error}</div>
      ) : null}

      <section className="overflow-hidden rounded-2xl border border-white/10 bg-card/80 shadow-[0_18px_50px_rgba(0,0,0,0.18)]">
        <div className="border-b border-white/10 px-5 pt-4">
          <div className="flex flex-wrap items-end gap-2">
            <button
              type="button"
              onClick={() => setWorkspaceTab("queue")}
              className={cn(
                "rounded-t-xl border border-b-0 px-4 py-2.5 text-sm font-medium transition-colors",
                workspaceTab === "queue"
                  ? "border-white/15 bg-white/[0.05] text-white"
                  : "border-transparent text-gray-400 hover:text-white",
              )}
            >
              Active Recommendations
              <span className="ml-2 rounded-full bg-white/10 px-2 py-0.5 text-xs text-gray-300">{activeCards.length}</span>
            </button>
            <button
              type="button"
              onClick={() => setWorkspaceTab("review")}
              className={cn(
                "rounded-t-xl border border-b-0 px-4 py-2.5 text-sm font-medium transition-colors",
                workspaceTab === "review"
                  ? "border-white/15 bg-white/[0.05] text-white"
                  : "border-transparent text-gray-400 hover:text-white",
              )}
            >
              Review Workspace
              <span className="ml-2 rounded-full bg-white/10 px-2 py-0.5 text-xs text-gray-300">{selectedCard ? "1" : "0"}</span>
            </button>
          </div>
        </div>

        {workspaceTab === "queue" ? (
          <div>
            <div className="border-b border-white/10 bg-white/[0.02] px-5 py-4">
              <p className="text-xs font-medium uppercase tracking-[0.22em] text-gray-500">Decision Queue</p>
              <p className="mt-2 text-sm text-gray-400">Filter active recommendations, then open a card to review details in the workspace tab.</p>
              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
                  <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Pending</p>
                  <p className="mt-1 text-lg font-semibold text-white">{activeCards.length}</p>
                </div>
                <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
                  <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Resolved</p>
                  <p className="mt-1 text-lg font-semibold text-white">{resolvedCards.length}</p>
                </div>
                <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
                  <p className="text-[11px] uppercase tracking-[0.18em] text-gray-500">Avg priority</p>
                  <p className="mt-1 text-lg font-semibold text-white">{averagePriority.toFixed(1)}</p>
                </div>
              </div>
            </div>

            <div className="sticky top-0 z-10 space-y-4 border-b border-white/10 bg-card/95 p-4 backdrop-blur">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-500" />
                <input
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Search SKU, issue, or action..."
                  className="w-full rounded-xl border border-white/10 bg-white/5 py-2.5 pl-10 pr-3 text-sm text-white outline-none transition-colors placeholder:text-gray-500 focus:border-white/20"
                />
              </div>
              <div className="grid gap-3">
                <div className="grid gap-2 sm:grid-cols-[72px_minmax(0,1fr)] sm:items-center">
                  <p className="text-xs font-medium uppercase tracking-[0.18em] text-gray-500">Status</p>
                  <div className="flex flex-wrap gap-2">
                    {(["All", "Pending", "Approved", "Rejected"] as const).map((filter) => (
                      <button
                        key={filter}
                        type="button"
                        onClick={() => setStatusFilter(filter)}
                        className={cn(
                          "rounded-full border px-3 py-1 text-sm transition-colors",
                          statusFilter === filter
                            ? "border-white/20 bg-white/10 text-white"
                            : "border-white/10 text-gray-400 hover:bg-white/5",
                        )}
                      >
                        {filter}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid gap-2 sm:grid-cols-[72px_minmax(0,1fr)] sm:items-center">
                  <p className="text-xs font-medium uppercase tracking-[0.18em] text-gray-500">Urgency</p>
                  <div className="flex flex-wrap gap-2">
                    {(["All", "Critical", "High", "Medium", "Low"] as const).map((filter) => (
                      <button
                        key={filter}
                        type="button"
                        onClick={() => setUrgencyFilter(filter)}
                        className={cn(
                          "rounded-full border px-3 py-1 text-sm transition-colors",
                          urgencyFilterClasses(filter, urgencyFilter === filter),
                        )}
                      >
                        {filter}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
              <div className="grid gap-2 sm:grid-cols-[72px_minmax(0,1fr)] sm:items-center">
                <p className="text-xs font-medium uppercase tracking-[0.18em] text-gray-500">Sort</p>
                <select
                  value={sortKey}
                  onChange={(event) => setSortKey(event.target.value as "priority" | "confidence" | "newest")}
                  className="w-full rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white outline-none"
                >
                  <option value="priority">Priority Score</option>
                  <option value="confidence">Confidence Score</option>
                  <option value="newest">Newest First</option>
                </select>
              </div>
            </div>

            <div className="max-h-[calc(100vh-18rem)] overflow-y-auto p-4">
              {loading ? (
                <div className="space-y-3">
                  {Array.from({ length: 4 }).map((_, index) => (
                    <div key={index} className="h-32 animate-pulse rounded-xl bg-white/10" />
                  ))}
                </div>
              ) : activeCards.length === 0 ? (
                <div className="rounded-xl border border-white/10 bg-white/5 p-5 text-sm text-gray-400">
                  No active decision cards match your filters.
                  <button
                    type="button"
                    onClick={() => {
                      setStatusFilter("All");
                      setUrgencyFilter("All");
                    }}
                    className="mt-4 block rounded-lg border border-white/10 px-4 py-2 text-sm text-gray-300 transition-colors hover:bg-white/5"
                  >
                    Reset filters
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center justify-between px-1">
                    <p className="text-sm font-semibold text-white">Active recommendations</p>
                    <p className="text-xs text-gray-500">{activeCards.length} visible</p>
                  </div>
                  {activeCards.map((card) => (
                    <div key={card.card_id} className="space-y-2">
                      <DecisionCardItem
                        card={{ ...card, status: statusCache[card.card_id]?.status ?? card.status }}
                        mode="compact"
                        isSelected={selectedCardId === card.card_id}
                        onSelect={selectCard}
                      />
                      <div className="flex justify-end">
                        <ExplainButton cardId={card.card_id} isSimulated={false} />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="mt-6 border-t border-white/10 pt-6">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-white">Resolved</p>
                    <p className="text-xs text-gray-500">Approved and rejected cards stay visible for audit context.</p>
                  </div>
                  {resolvedCards.length > 3 ? (
                    <button
                      type="button"
                      onClick={() => setShowResolved((current) => !current)}
                      className="text-sm text-primary transition-colors hover:text-primary/80"
                    >
                      {showResolved ? "Hide resolved" : `Show ${resolvedCards.length} resolved cards`}
                    </button>
                  ) : null}
                </div>
                <div className="space-y-3">
                  {(showResolved ? resolvedCards : resolvedCards.slice(0, 3)).map((card) => {
                    const effectiveStatus = statusCache[card.card_id]?.status ?? card.status;

                    return (
                      <div key={card.card_id} className="space-y-2">
                        <button
                          type="button"
                          onClick={() => selectCard(card.card_id)}
                          className={cn(
                            "flex w-full items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left transition-colors hover:border-white/20 hover:bg-white/[0.06]",
                            selectedCardId === card.card_id ? "border-white/20 bg-white/[0.08]" : "border-white/10 bg-white/[0.03]",
                          )}
                        >
                          <div className="min-w-0">
                            <p className="truncate font-medium text-white">{card.sku_name}</p>
                            <p className="mt-1 text-xs text-gray-500">{card.sku_id}</p>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", urgencyFilterClasses(card.operational_impact.urgency_tier as "All" | "Critical" | "High" | "Medium" | "Low", true))}>
                              {card.operational_impact.urgency_tier}
                            </span>
                            <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", resolvedStatusTone(effectiveStatus))}>
                              {effectiveStatus === "approved" ? "Approved" : "Rejected"}
                            </span>
                          </div>
                        </button>
                        <div className="flex justify-end">
                          <ExplainButton cardId={card.card_id} isSimulated={false} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-4 p-4">
            <div className="rounded-2xl border border-white/10 bg-card/60 px-5 py-4">
              <p className="text-xs font-medium uppercase tracking-[0.22em] text-gray-500">Review Workspace</p>
              <p className="mt-2 text-sm text-gray-400">Deep-dive into issue context, financial impact, and workflow actions for the selected recommendation.</p>
            </div>

            <DecisionDetailWorkspace
              card={selectedCard ? { ...selectedCard, status: statusCache[selectedCard.card_id]?.status ?? selectedCard.status } : null}
              status={selectedCardId ? statusCache[selectedCardId]?.status ?? selectedCard?.status ?? null : null}
              history={selectedCardId ? historyCache[selectedCardId] ?? [] : []}
              loading={detailLoading}
              error={detailError}
              onApprove={() => setApproveDialogOpen(true)}
              onReject={() => setRejectDialogOpen(true)}
              actionDisabled={actionInFlightCardId === selectedCardId}
              actionError={actionError}
            />
          </div>
        )}
      </section>

      <ConfirmApproveDialog
        isOpen={approveDialogOpen}
        onClose={() => setApproveDialogOpen(false)}
        onConfirm={() => {
          setApproveDialogOpen(false);
          void applyAction("approve");
        }}
      />
      <ConfirmRejectDialog
        isOpen={rejectDialogOpen}
        onClose={() => setRejectDialogOpen(false)}
        onConfirm={(reason) => {
          setRejectDialogOpen(false);
          void applyAction("reject", reason);
        }}
      />

      <div className="text-sm text-gray-500">
        Need a quick executive summary instead? <Link href="/dashboard" className="text-primary hover:text-primary/80">Back to Dashboard</Link>
      </div>
    </div>
  );
}

export default function DecisionsPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-white/10" />}>
      <DecisionsPageContent />
    </Suspense>
  );
}
