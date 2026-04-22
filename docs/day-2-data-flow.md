# SENTINEL Day 2 Data Flow

## End-to-End Workflow

The MVP centers on one business workflow from signal detection to human action.

## Workflow Steps

1. The frontend requests a selected SKU or dashboard summary from the backend.
2. The backend loads seed data for sales history, current inventory, supplier assignments, and recent events.
3. The Demand Forecaster Agent calculates a short-horizon demand projection.
4. The Inventory Optimizer Agent evaluates coverage days, reorder threshold, and stockout exposure.
5. The Supplier Risk Agent scores supplier risk using seed data and optional external signals.
6. The Orchestrator Service combines the three outputs into one recommendation.
7. The backend returns a decision card with confidence, business impact, and reasons.
8. The user approves or rejects the recommendation from the frontend.
9. The backend stores the action in the audit trail and returns the updated status.

## Decision Logic

The orchestrator should prioritize a recommendation when all of the following are true:

- forecasted demand is meaningfully above the recent baseline
- projected inventory falls below the safe threshold
- primary supplier risk is elevated or recovery time is too long

If the criteria are not met, the system may still return a monitoring card instead of an urgent action card.

## Data Flow Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant B as Backend API
    participant DF as Demand Forecaster
    participant IO as Inventory Optimizer
    participant SR as Supplier Risk
    participant O as Orchestrator
    participant A as Audit Trail

    U->>F: Open dashboard or SKU view
    F->>B: Request summary or SKU decision
    B->>DF: Get forecast
    B->>IO: Get inventory risk
    B->>SR: Get supplier risk
    DF-->>B: Forecast result
    IO-->>B: Stock risk result
    SR-->>B: Supplier risk result
    B->>O: Combine agent outputs
    O-->>B: Decision card
    B-->>F: Decision payload
    U->>F: Approve or reject
    F->>B: Submit decision action
    B->>A: Record action
    A-->>B: Stored
    B-->>F: Updated status
```

## Primary Data Entities

- SKU
- Sales history
- Inventory position
- Supplier
- Supplier event or risk signal
- Recommendation
- Audit log entry

## MVP Input Sources

- Simulated sales and inventory data
- Simulated supplier catalog and event data
- Optional free-tier weather or news signal for enrichment

## MVP Output Objects

- Forecast summary
- Inventory risk summary
- Supplier risk summary
- Decision card
- Approval action result
