"use client";

import { useCallback, useEffect, useState } from "react";

import type { DecisionCard } from "@/hooks/useDecisions";

export type AuditEntry = {
  id: string;
  timestamp: string;
  action: "approved" | "rejected" | "created";
  card_id: string;
  sku_name: string;
  urgency_tier: string;
  actor: "AI Agent" | "Manager";
  cost: number;
  supplier_name: string;
};

type AuditTrailListener = (entries: AuditEntry[]) => void;

let auditEntries: AuditEntry[] = [];
const auditListeners = new Set<AuditTrailListener>();

function emitEntries() {
  const snapshot = [...auditEntries];
  auditListeners.forEach((listener) => listener(snapshot));
}

function syncCreatedEntries(decisions: DecisionCard[]) {
  const existingCreatedCardIds = new Set(
    auditEntries.filter((entry) => entry.action === "created").map((entry) => entry.card_id),
  );

  const createdEntries = decisions
    .filter((decision) => !existingCreatedCardIds.has(decision.card_id))
    .map<AuditEntry>((decision) => ({
      id: crypto.randomUUID(),
      timestamp: decision.generated_at,
      action: "created",
      card_id: decision.card_id,
      sku_name: decision.sku_name,
      urgency_tier: decision.operational_impact.urgency_tier,
      actor: "AI Agent",
      cost: decision.financial_impact.estimated_reorder_cost,
      supplier_name: "Primary supplier context",
    }));

  if (createdEntries.length === 0) {
    return;
  }

  auditEntries = [...auditEntries, ...createdEntries].sort(
    (left, right) => new Date(right.timestamp).getTime() - new Date(left.timestamp).getTime(),
  );
  emitEntries();
}

function prependEntry(entry: AuditEntry) {
  auditEntries = [entry, ...auditEntries];
  emitEntries();
}

export function useAuditTrail(decisions: DecisionCard[]) {
  const [entries, setEntries] = useState<AuditEntry[]>(auditEntries);

  useEffect(() => {
    const listener: AuditTrailListener = (nextEntries) => {
      setEntries(nextEntries);
    };

    auditListeners.add(listener);
    listener(auditEntries);

    return () => {
      auditListeners.delete(listener);
    };
  }, []);

  useEffect(() => {
    syncCreatedEntries(decisions);
  }, [decisions]);

  const addEntry = useCallback((entry: AuditEntry) => {
    prependEntry(entry);
  }, []);

  return {
    entries,
    addEntry,
  };
}
