# SENTINEL Page Definitions

## 1. Executive Dashboard

Purpose:
- Give a project manager or stakeholder a quick summary of system health and current risk

Must-have sections:
- KPI cards for health score, active risks, pending decisions, and projected impact
- top risk events list
- latest decision card or action feed

Primary user question:
- "What is happening right now, and do I need to act?"

## 2. Inventory Planner

Purpose:
- Let the user inspect SKU-level demand and stock exposure

Must-have sections:
- SKU list with status
- SKU detail panel
- forecast summary
- inventory risk summary
- decision card with approve or reject actions

Primary user question:
- "Which SKU is at risk, why, and what should we do?"

## 3. Supplier Risk Center

Purpose:
- Show supplier health and explain why a supplier is considered risky

Must-have sections:
- supplier table
- risk score and risk level
- reason tags or recent events
- supplier detail panel

Primary user question:
- "Which suppliers are becoming risky, and how does that affect inventory decisions?"

## Shared UX Rules

- Every page should feel like part of one product, not separate mini apps.
- Every recommendation should be explainable in plain business language.
- The UI should show whether data is simulated or externally enriched when relevant.
- Status colors must be consistent across inventory, supplier risk, and decisions.
