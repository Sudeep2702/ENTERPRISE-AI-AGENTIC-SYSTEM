# Progress Log

## Day 1

- Defined the MVP scope, success criteria, and starter repository structure for SENTINEL.

## Day 2

- Defined the MVP architecture, workflow data flow, initial API contracts, and page definitions.

## Day 3

- Built the Next.js frontend shell with shared layout, mock-data pages, and verified lint, build, and dev server startup.

## Day 4

- Built the FastAPI backend skeleton with async SQLite wiring, centralized mock data, modular routes, agent stubs, and verified uvicorn plus Swagger docs.

## Day 5

- Generated a realistic industrial supply chain dataset, added seed/reset admin controls, and verified the seeded backend routes with live mock data.

## Day 6

- Built the weighted-moving-average Demand Forecaster Agent v1, added the GET forecast endpoint, and wired the Inventory Planner forecast panel to live backend data.

## Day 7

- Built the Supplier Risk Agent v1 with weighted factor scoring, added supplier-risk list/detail APIs, and wired the Supplier Risk Center table plus detail drawer to live backend data.

## Day 8

- Built the Inventory Optimizer Agent v1 with safety stock, EOQ, stockout projection, and supplier-risk-aware recommendations, then wired the Inventory Planner table and detail panel to the live optimizer API.

## Day 9

- Built the Orchestrator layer to run demand, inventory, and supplier-risk agents in sequence, compute rule-based priority and confidence scores, generate top decision cards, and cache the latest orchestrator result in memory.

## Day 10

- Built the Approval Workflow backend with persistent decision status tracking, append-only audit logging, validated state transitions, mock downstream approval execution references, and live approval APIs for decision cards.

## Day 11

- Wired the Executive Dashboard to live backend data for KPI cards, supply chain health scoring, active supplier risk events, and latest AI decision cards with working approve/reject actions.
- Reworked the Inventory Planner into a split workspace so the SKU recommendation table stays on the left while the selected SKU forecast and reorder recommendation live in a sticky, independently scrollable detail panel on the right.

## Day 12

- Extended the Inventory Planner with summary stats, stronger SKU row health signals, a 60-day inventory projection chart, and richer supplier-risk-aware reorder actions in the detail workspace.

## Day 13

- Extended the Supplier Risk Center into a full risk workspace with KPI summary cards, tier distribution donut, client-side search and tier filters, sortable enriched supplier table, and a cached right-side detail drawer with factor breakdowns, sparkline trends, SKU context, and alternate supplier guidance.

## Day 14

- Built the Decision Card UI with a dedicated `/decisions` review workspace, shared compact decision card component, optimistic approve/reject flow with workflow-history detail, and dashboard integration that now surfaces the top pending cards with a direct handoff into the full decision page.

## Day 15

- Wired the decision approval workflow end-to-end with a shared frontend decisions store, optimistic approve/reject actions, live KPI updates, session audit trail entries, dashboard toast notifications, and inventory-page approval actions that now stay consistent with the dashboard decision state.

## Day 16

- Polished the UX layer with shared enterprise formatting utilities, cleaner loading and empty states, and tighter page copy across Dashboard, Inventory, and Suppliers.
- Reworked supplier and inventory review flows so detailed context opens only on interaction, using focused right-side drawers instead of permanently colliding side panels or long-scroll detail sections.
- Tightened the Supplier Risk Center watchlist and Inventory Planner workspace so managers can click a row, get a pop-up review drawer, and see the key recommendation or risk context immediately without hunting through the page.

## Day 18

- Added a deterministic explainability backend for decision cards, with PM summaries, ranked driving factors, flip conditions, assumptions, alternatives, historical baseline fallbacks, data freshness, and an optional failure-safe LLM narrative layer.
- Registered live explainability endpoints under `/api/v1/explain` and added backend coverage proving the drawer contract works for live cards plus simulation-compatible `SIMCARD-*` aliases without disturbing the approval workflow.
- Wired reusable Explain actions into the Dashboard and Decisions page so managers can open a right-side explainability drawer and understand why a recommendation exists, how it was calculated, and what alternatives or data freshness constraints apply.

## Day 19

- Added first-time deployment infrastructure for the monorepo with a root `.gitignore`, Render blueprint manifest, Vercel frontend config, refreshed backend and frontend `.env.example` files, and a README deployment guide for Supabase, Render, and Vercel.
- Upgraded the backend runtime for dual-environment database support so local SQLite continues to work while production can switch to Supabase Postgres purely through `DATABASE_URL`, and tightened CORS to use `FRONTEND_URL` when present.
- Hardened production reliability with a non-failing `/api/v1/health` endpoint, graceful Day 18 LLM narrative fallback behavior when API keys are absent, an idempotent demo seeding script for the mock-data story plus workflow states, and a standalone smoke test script for backend deployment verification.
