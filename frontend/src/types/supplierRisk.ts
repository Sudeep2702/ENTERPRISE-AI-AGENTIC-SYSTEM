export type RiskTier = "Low" | "Guarded" | "Elevated" | "Critical";

export type SupplierRiskReason = {
  factor_name: string;
  contribution: number;
  description: string;
};

export type AlternateSupplier = {
  supplier_id: string;
  supplier_name: string;
  risk_tier: string;
  note: string | null;
} | null;

export type SupplierSkuLink = {
  sku_id: string;
  sku_name: string;
};

export type SupplierRiskScore = {
  supplier_id: string;
  supplier_name: string;
  country: string;
  region: string;
  final_score: number;
  risk_tier: RiskTier;
  top_reasons: SupplierRiskReason[];
  factor_scores: Record<string, number>;
  active_flag_event_id: string | null;
  generated_at: string;
  alternate_supplier?: AlternateSupplier;
  data_warning?: string | null;
  skus_supplied?: SupplierSkuLink[];
};

export type SupplierRiskListResponse = {
  suppliers: SupplierRiskScore[];
  generated_at: string;
  total_count: number;
  critical_count: number;
  elevated_count: number;
  guarded_count?: number;
};
