"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import type {
  DecisionCard as BaseDecisionCard,
  DecisionCardStatus,
  DecisionStatus,
  OrchestratorResult,
} from "@/types/decisionCard";

export interface DecisionCard extends BaseDecisionCard {}

type DecisionsStoreState = {
  decisions: DecisionCard[];
  loading: boolean;
  error: string | null;
  initialized: boolean;
};

type DecisionListener = (state: DecisionsStoreState) => void;

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const REFRESH_INTERVAL_MS = 60000;

let storeState: DecisionsStoreState = {
  decisions: [],
  loading: true,
  error: null,
  initialized: false,
};
const listeners = new Set<DecisionListener>();
let refreshIntervalId: number | null = null;
let subscriberCount = 0;
let fetchInFlight: Promise<void> | null = null;

function emitState() {
  const snapshot = {
    ...storeState,
    decisions: [...storeState.decisions],
  };
  listeners.forEach((listener) => listener(snapshot));
}

function normalizeDecisionStatus(state: string): DecisionStatus {
  if (state === "approved" || state === "rejected") {
    return state;
  }

  return "pending";
}

function sameCalendarDay(isoDate: string, today: Date): boolean {
  const parsedDate = new Date(isoDate);
  return (
    parsedDate.getFullYear() === today.getFullYear() &&
    parsedDate.getMonth() === today.getMonth() &&
    parsedDate.getDate() === today.getDate()
  );
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") {
    return fallback;
  }

  const detail = (payload as { detail?: unknown }).detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const firstDetail = detail.find(
      (entry): entry is { msg?: string } => typeof entry === "object" && entry !== null && "msg" in entry,
    );

    if (firstDetail?.msg) {
      return firstDetail.msg;
    }
  }

  return fallback;
}

async function fetchDecisionStatus(cardId: string): Promise<DecisionStatus | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/status`);
    if (response.status === 404 || !response.ok) {
      return null;
    }

    const payload = (await response.json()) as { current_state: string };
    return normalizeDecisionStatus(payload.current_state);
  } catch {
    return null;
  }
}

async function reconcileDecisionStatus(cardId: string) {
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/status`);
    if (!response.ok) {
      return;
    }

    const payload = (await response.json()) as DecisionCardStatus & { current_state?: string };
    const nextStatus = normalizeDecisionStatus(payload.current_state ?? payload.status);
    storeState = {
      ...storeState,
      decisions: storeState.decisions.map((decision) =>
        decision.card_id === cardId ? { ...decision, status: nextStatus } : decision,
      ),
    };
    emitState();
  } catch {
    // Reconciliation failure should not crash the app. The optimistic state
    // remains visible, and the next background refresh will resync.
  }
}

async function fetchDecisionsInternal(force = false) {
  if (fetchInFlight && !force) {
    return fetchInFlight;
  }

  fetchInFlight = (async () => {
    storeState = {
      ...storeState,
      loading: true,
      error: null,
    };
    emitState();

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/orchestrate/latest`);
      if (!response.ok) {
        throw new Error("Decision cards could not be loaded.");
      }

      const payload = (await response.json()) as OrchestratorResult;
      const statuses = await Promise.all(payload.cards.map((card) => fetchDecisionStatus(card.card_id)));
      const decisions = payload.cards.map((card, index) => ({
        ...card,
        status: statuses[index] ?? card.status,
      }));

      storeState = {
        decisions,
        loading: false,
        error: null,
        initialized: true,
      };
      emitState();
    } catch (caughtError) {
      const message = caughtError instanceof Error ? caughtError.message : "Decision cards could not be loaded.";
      storeState = {
        ...storeState,
        loading: false,
        error: message,
        initialized: true,
      };
      emitState();
    } finally {
      fetchInFlight = null;
    }
  })();

  return fetchInFlight;
}

function ensurePolling() {
  if (refreshIntervalId !== null || typeof window === "undefined") {
    return;
  }

  refreshIntervalId = window.setInterval(() => {
    void fetchDecisionsInternal();
  }, REFRESH_INTERVAL_MS);
}

function cleanupPolling() {
  if (subscriberCount === 0 && refreshIntervalId !== null) {
    window.clearInterval(refreshIntervalId);
    refreshIntervalId = null;
  }
}

async function applyDecisionAction(cardId: string, action: "approve" | "reject", reason?: string) {
  const previousDecisions = storeState.decisions;

  // We optimistically update the local decision status immediately so KPI
  // counts and decision cards respond without a full page reload.
  storeState = {
    ...storeState,
    decisions: storeState.decisions.map((decision) =>
      decision.card_id === cardId
        ? { ...decision, status: action === "approve" ? "approved" : "rejected" }
        : decision,
    ),
  };
  emitState();

  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/decision/${cardId}/action`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        action,
        user_id: "manager_dashboard",
        ...(action === "reject" ? { reason: reason ?? "Rejected from manager workflow" } : {}),
      }),
    });

    if (!response.ok) {
      const payload = (await response.json().catch(() => null)) as unknown;
      throw new Error(extractErrorMessage(payload, "Decision action failed."));
    }

    await reconcileDecisionStatus(cardId);
  } catch (caughtError) {
    // If the PATCH fails, we restore the exact pre-click state so the UI and
    // KPI counters remain truthful.
    storeState = {
      ...storeState,
      decisions: previousDecisions,
    };
    emitState();
    throw caughtError;
  }
}

export function buildDecisionCardId(skuId: string, generatedAt: string) {
  const parsed = new Date(generatedAt);
  const stampSource = Number.isNaN(parsed.getTime()) ? new Date() : parsed;
  const stamp = stampSource.toISOString().slice(0, 10).replace(/-/g, "");
  return `CARD-${skuId}-${stamp}`;
}

export function useDecisions() {
  const [state, setState] = useState<DecisionsStoreState>(storeState);

  useEffect(() => {
    const listener: DecisionListener = (nextState) => {
      setState(nextState);
    };

    listeners.add(listener);
    subscriberCount += 1;
    listener(storeState);

    if (!storeState.initialized) {
      void fetchDecisionsInternal();
    }

    ensurePolling();

    return () => {
      listeners.delete(listener);
      subscriberCount = Math.max(0, subscriberCount - 1);
      cleanupPolling();
    };
  }, []);

  const pendingCount = useMemo(
    () => state.decisions.filter((decision) => decision.status === "pending").length,
    [state.decisions],
  );

  const todayCount = useMemo(() => {
    const today = new Date();
    return state.decisions.filter((decision) => sameCalendarDay(decision.generated_at, today)).length;
  }, [state.decisions]);

  const approveCard = useCallback(async (cardId: string) => {
    await applyDecisionAction(cardId, "approve");
  }, []);

  const rejectCard = useCallback(async (cardId: string, reason?: string) => {
    await applyDecisionAction(cardId, "reject", reason);
  }, []);

  const refresh = useCallback(() => {
    void fetchDecisionsInternal(true);
  }, []);

  return {
    decisions: state.decisions,
    loading: state.loading,
    error: state.error,
    approveCard,
    rejectCard,
    pendingCount,
    todayCount,
    refresh,
  };
}
