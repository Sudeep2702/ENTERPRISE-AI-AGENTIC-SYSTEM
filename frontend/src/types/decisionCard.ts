export type DecisionStatus = "pending" | "approved" | "rejected";
export type DecisionUrgency = "Critical" | "High" | "Medium" | "Low" | "Overstock";

export type AlternativeAction = {
  action_id: string;
  title: string;
  description: string;
  trade_off: string;
};

export type FinancialImpact = {
  estimated_revenue_at_risk: number;
  estimated_reorder_cost: number;
  currency: string;
};

export type OperationalImpact = {
  days_until_stockout: number;
  affected_sku_count: number;
  urgency_tier: DecisionUrgency;
  supplier_risk_tier: string;
  lead_time_days_adjusted: number;
};

export type DecisionSupplierReason = {
  factor_name: string;
  contribution: number;
  description: string;
};

export type DecisionCard = {
  card_id: string;
  generated_at: string;
  status: DecisionStatus;
  sku_id: string;
  sku_name: string;
  issue: string;
  priority_score: number;
  confidence_score: number;
  recommended_action: string;
  recommendation_detail: string;
  financial_impact: FinancialImpact;
  operational_impact: OperationalImpact;
  alternatives: AlternativeAction[];
  demand_trend: string;
  supplier_risk_score: number;
  top_supplier_reasons: DecisionSupplierReason[];
  forecast_confidence: number;
  agents_used: string[];
  warnings: string[];
};

export type OrchestratorResult = {
  run_id: string;
  generated_at: string;
  total_skus_evaluated: number;
  eligible_skus: number;
  cards: DecisionCard[];
  skus_with_warnings: number;
  cache_hit: boolean;
};

export type WorkflowHistoryEntry = {
  id?: number;
  action: string;
  timestamp: string;
  user: string;
  reason?: string | null;
};

export type DecisionCardStatus = {
  card_id: string;
  status: DecisionStatus;
  updated_at?: string;
};
