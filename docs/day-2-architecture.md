# SENTINEL Day 2 Architecture

## MVP Architecture Goal

The MVP architecture is designed to support one closed-loop workflow: detect a demand-driven supply risk, generate a recommendation, and allow a human to approve or reject it. The design is intentionally simple so it can be implemented quickly while still reflecting an enterprise-style structure.

## High-Level Components

- Frontend application
- Backend API
- Agent services
- Orchestrator service
- Seed or mock data layer
- Audit trail store

## Component Responsibilities

### Frontend

- Renders dashboard, planner, and supplier views
- Calls backend APIs
- Displays recommendation cards and approval actions
- Shows the latest status after decisions are taken

### Backend API

- Exposes REST endpoints for frontend consumption
- Coordinates calls to agent services
- Returns normalized response payloads
- Processes approve or reject actions

### Agent Services

- Demand Forecaster Agent: projects SKU demand
- Inventory Optimizer Agent: evaluates stock coverage and reorder need
- Supplier Risk Agent: scores supplier exposure using simulated and optional real signals

### Orchestrator Service

- Combines outputs from the three agents
- Applies business rules to prioritize actions
- Produces a single decision card payload for the UI

### Data Layer

- Stores seed data for SKU, inventory, supplier, and event records
- Can start with JSON, CSV, or SQLite and later move to PostgreSQL

### Audit Trail

- Records recommendation actions and their timestamps
- Tracks whether an action is pending, approved, or rejected

## System Diagram

```mermaid
flowchart LR
    A["Frontend: Next.js Dashboard"] --> B["Backend API: FastAPI"]
    B --> C["Demand Forecaster Agent"]
    B --> D["Inventory Optimizer Agent"]
    B --> E["Supplier Risk Agent"]
    C --> F["Orchestrator Service"]
    D --> F
    E --> F
    F --> G["Decision Card Response"]
    G --> A
    B --> H["Seed Data / Mock Data Store"]
    B --> I["Audit Trail Store"]
```

## Implementation Notes

- Keep all orchestration inside the backend at first instead of introducing a complex agent framework immediately.
- Build deterministic business logic first, then layer AI-generated explanation text if time permits.
- Treat external APIs as optional enrichments, not as blockers for the core flow.

## Why This Architecture Is Right for the MVP

This structure is simple enough to implement in a few weeks, but still mirrors how a larger enterprise system would separate UI, APIs, agent logic, orchestration, and traceability.
