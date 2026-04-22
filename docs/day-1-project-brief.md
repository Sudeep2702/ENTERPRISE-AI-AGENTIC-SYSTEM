# SENTINEL Day 1 Project Brief

## Project Summary

SENTINEL is a supply chain decision-intelligence MVP designed to help operations teams detect inventory risk early and respond with AI-assisted recommendations. The Day 1 goal is not to build the full enterprise platform, but to freeze a credible MVP that can be delivered in 20 days and demonstrated confidently to a project manager.

## Problem Statement

Supply chain teams often work across spreadsheets, dashboards, and disconnected systems, which delays action when demand shifts or supplier risk rises. This MVP focuses on a single business problem: identifying when a SKU is at risk because demand is increasing, inventory coverage is falling, and supplier conditions are deteriorating. The system should surface this risk as one explainable decision card instead of fragmented alerts.

## MVP Goal

Deliver a working prototype that turns simulated enterprise data plus a small number of external signals into one end-to-end workflow:

1. Detect a demand spike for a SKU.
2. Assess inventory exposure and projected stockout risk.
3. Check supplier risk conditions.
4. Generate a recommendation with confidence and business impact.
5. Allow a user to approve or reject the recommendation.

## Users

- Project Manager or stakeholder reviewing the prototype
- Inventory Planner reviewing SKU-level exposure
- Procurement or operations user reviewing the recommendation

## Frozen MVP Scope

### In Scope

- Three agents:
  - Demand Forecaster Agent
  - Inventory Optimizer Agent
  - Supplier Risk Agent
- Lightweight orchestrator service that combines agent outputs
- Three frontend pages:
  - Executive Dashboard
  - Inventory Planner
  - Supplier Risk Center
- Decision card with:
  - recommendation
  - supporting reasons
  - confidence score
  - estimated business impact
  - approve or reject action
- Simulated enterprise datasets for SKU, inventory, supplier, and event data
- One or two real external signals if time permits, such as weather or news
- Audit trail for recommendation actions
- Deployable MVP demo

### Out of Scope

- Full seven-agent architecture
- SAP, Oracle, or carrier production integrations
- Multi-tenancy
- Full RBAC
- Real-time streaming with Kafka
- Databricks, Feast, Weaviate, or other platform-scale infrastructure
- Autonomous execution into live enterprise systems
- Advanced scenario simulation beyond a simple demo event injector

## Technical Direction

- Frontend: Next.js with TypeScript and Tailwind CSS
- Backend: FastAPI
- Data: simulated ERP-style datasets plus optional free-tier external APIs
- Charts: a lightweight charting library suitable for dashboard views
- Storage: simple database or file-backed seed data for MVP

## Why This Scope Works

This scope is intentionally small enough to finish in 20 days while still demonstrating product thinking, AI workflow design, backend reasoning, and frontend execution. It proves understanding of the full enterprise vision without pretending to deliver enterprise-scale integrations.
