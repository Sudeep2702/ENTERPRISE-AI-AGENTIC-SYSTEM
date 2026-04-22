"use client";

import { useEffect, useState } from "react";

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

type DecisionCard = {
  card_id: string;
  generated_at: string;
  status: string;
};

type OrchestratorResponse = {
  cards: DecisionCard[];
};

type DashboardKPIState = {
  healthScore: number;
  activeRiskEvents: number;
  suppliersMonitored: number;
  aiDecisionsToday: number;
  pendingApprovals: number;
  loading: boolean;
  error: string | null;
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

function isCriticalRisk(tier: SupplierRiskTier): boolean {
  return tier === "Critical";
}

function isSameCalendarDay(isoDate: string, today: Date): boolean {
  const parsedDate = new Date(isoDate);
  return (
    parsedDate.getFullYear() === today.getFullYear() &&
    parsedDate.getMonth() === today.getMonth() &&
    parsedDate.getDate() === today.getDate()
  );
}

export function useDashboardKPIs(): DashboardKPIState {
  const [state, setState] = useState<DashboardKPIState>({
    healthScore: 100,
    activeRiskEvents: 0,
    suppliersMonitored: 0,
    aiDecisionsToday: 0,
    pendingApprovals: 0,
    loading: true,
    error: null,
  });

  useEffect(() => {
    const controller = new AbortController();

    async function loadDashboardKPIs() {
      setState((currentState) => ({ ...currentState, loading: true, error: null }));

      const today = new Date();
      const [supplierResult, decisionResult] = await Promise.allSettled([
        fetch(`${API_BASE_URL}/api/v1/supplier-risk`, {
          signal: controller.signal,
        }),
        fetch(`${API_BASE_URL}/api/v1/orchestrate/latest`, {
          signal: controller.signal,
        }),
      ]);

      if (controller.signal.aborted) {
        return;
      }

      let suppliers: SupplierRiskItem[] = [];
      let cards: DecisionCard[] = [];
      const errors: string[] = [];

      if (supplierResult.status === "fulfilled") {
        if (!supplierResult.value.ok) {
          errors.push("Supplier risk metrics are unavailable.");
        } else {
          const payload = (await supplierResult.value.json()) as SupplierRiskResponse;
          suppliers = payload.suppliers;
        }
      } else {
        errors.push("Supplier risk metrics are unavailable.");
      }

      if (decisionResult.status === "fulfilled") {
        if (!decisionResult.value.ok) {
          errors.push("Decision metrics are unavailable.");
        } else {
          const payload = (await decisionResult.value.json()) as OrchestratorResponse;
          cards = payload.cards;
        }
      } else {
        errors.push("Decision metrics are unavailable.");
      }

      const calculatedHealthScore = suppliers.reduce((score, supplier) => {
        if (isCriticalRisk(supplier.risk_tier)) {
          return score - 15;
        }
        // The Day 11 scoring rule only subtracts 5 for explicit "High" risk.
        // The live backend currently returns "Elevated" instead, so we keep the
        // score logic aligned to the spec and do not down-rank "Elevated" here.
        if (supplier.risk_tier === "High") {
          return score - 5;
        }
        return score;
      }, 100);

      const activeRiskEvents = suppliers.filter(
        (supplier) => isCriticalRisk(supplier.risk_tier) || supplier.risk_tier === "High",
      ).length;

      setState({
        healthScore: Math.max(0, Math.min(100, Math.round(calculatedHealthScore))),
        activeRiskEvents,
        suppliersMonitored: suppliers.length,
        aiDecisionsToday: cards.filter((card) => isSameCalendarDay(card.generated_at, today)).length,
        pendingApprovals: cards.filter((card) => card.status === "pending").length,
        loading: false,
        error: errors.length > 0 ? errors.join(" ") : null,
      });
    }

    void loadDashboardKPIs();
    return () => controller.abort();
  }, []);

  return state;
}
