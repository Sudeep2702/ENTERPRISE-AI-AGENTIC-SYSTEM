# SENTINEL API Contracts

## API Design Principles

- Keep endpoints simple and frontend-focused
- Return predictable JSON payloads
- Prefer one composite decision endpoint for the core workflow
- Keep mutation endpoints explicit for approvals

## Endpoints

### `GET /health`

Purpose:
- Verify the backend is running

Response shape:

```json
{
  "status": "ok",
  "service": "sentinel-api"
}
```

### `GET /api/dashboard/summary`

Purpose:
- Return executive-level KPI data for the main dashboard

Response shape:

```json
{
  "healthScore": 82,
  "activeRisks": 4,
  "pendingDecisions": 2,
  "projectedImpact": 1250000,
  "topEvents": [
    {
      "id": "evt_001",
      "title": "Supplier risk rising in APAC",
      "severity": "high"
    }
  ]
}
```

### `GET /api/skus`

Purpose:
- Return SKU list for the planner page

Response shape:

```json
{
  "items": [
    {
      "skuId": "SKU-1001",
      "name": "Industrial Sensor Module",
      "stockStatus": "at-risk",
      "daysOfCover": 12
    }
  ]
}
```

### `GET /api/skus/{skuId}/decision`

Purpose:
- Return the full combined decision view for a selected SKU

Response shape:

```json
{
  "skuId": "SKU-1001",
  "forecast": {
    "trend": "up",
    "predictedDemand30d": 4800,
    "confidence": 0.84
  },
  "inventory": {
    "currentStock": 2100,
    "daysOfCover": 12,
    "stockoutRisk": "high"
  },
  "supplier": {
    "primarySupplier": "Supplier A",
    "riskScore": 74,
    "riskLevel": "elevated"
  },
  "decisionCard": {
    "status": "pending",
    "recommendedAction": "Place replenishment order with backup supplier",
    "confidence": 0.81,
    "estimatedImpact": 620000,
    "reasons": [
      "Demand forecast is above baseline",
      "Inventory is projected below threshold",
      "Primary supplier risk is elevated"
    ]
  }
}
```

### `GET /api/suppliers`

Purpose:
- Return the supplier list and risk overview

Response shape:

```json
{
  "items": [
    {
      "supplierId": "SUP-001",
      "name": "Supplier A",
      "riskScore": 74,
      "riskLevel": "elevated",
      "onTimeDelivery": 92
    }
  ]
}
```

### `POST /api/decisions/{decisionId}/approve`

Purpose:
- Approve a pending recommendation

Response shape:

```json
{
  "decisionId": "dec_001",
  "status": "approved",
  "updatedAt": "2026-04-15T11:00:00Z"
}
```

### `POST /api/decisions/{decisionId}/reject`

Purpose:
- Reject a pending recommendation

Response shape:

```json
{
  "decisionId": "dec_001",
  "status": "rejected",
  "updatedAt": "2026-04-15T11:00:00Z"
}
```

### `GET /api/audit-log`

Purpose:
- Return recent approval and rejection actions

Response shape:

```json
{
  "items": [
    {
      "id": "log_001",
      "decisionId": "dec_001",
      "action": "approved",
      "timestamp": "2026-04-15T11:00:00Z"
    }
  ]
}
```

## Notes

- The frontend can be built against these contracts even before full agent logic exists.
- The combined SKU decision endpoint is the highest-priority endpoint for the MVP.
