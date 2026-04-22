# SENTINEL

SENTINEL is a focused MVP of an enterprise AI supply chain intelligence platform. This repository is intentionally scoped for a 20-day delivery plan centered on one closed-loop workflow: detect demand and supply risk, generate an explainable recommendation, and let a user approve or reject that recommendation.

## Phase 1 MVP

- Frontend: Next.js dashboard for executive visibility and planner actions
- Backend: FastAPI services for agent logic and orchestration
- Agents: Demand Forecaster, Inventory Optimizer, Supplier Risk
- Workflow: Demand spike -> inventory risk -> supplier risk check -> decision card -> approval or rejection

## Day 1 Deliverables

- One-page project brief
- Frozen MVP scope
- Day 20 success criteria
- Starter folder structure for frontend and backend

## Repository Structure

- `docs/` project planning and delivery artifacts
- `frontend/` user interface application
- `backend/` API and agent services

## Deployment

### Prerequisites

- GitHub account (free)
- Supabase account (free) - supabase.com
- Render account (free) - render.com
- Vercel account (free) - vercel.com

### Step 1 - Push repo to GitHub

1. Initialise git in the repo root if this workspace is not already versioned.
2. Add all deployment files and application code.
3. Create a new GitHub repository.
4. Add the GitHub repository as your remote.
5. Push your default branch so Render and Vercel can connect to it.

### Step 2 - Set up Supabase database

- Create a new Supabase project.
- Go to Project Settings -> Database -> Connection string -> URI.
- Copy the URI and change `postgresql://` to `postgresql+asyncpg://`.
- This is your `DATABASE_URL`.

### Step 3 - Deploy backend to Render

- Connect your GitHub repo to Render.
- Render auto-detects `render.yaml`.
- Set environment variables in Render dashboard:
  - `DATABASE_URL` (Supabase URI from Step 2)
  - `FRONTEND_URL` (Vercel URL - set after Step 4)
  - `DEBUG` = `false`
- After first deploy, run the seed script via Render Shell:
  - `python -m backend.seed`
- Confirm health check:
  - `https://sentinel-api.onrender.com/api/v1/health`

### Step 4 - Deploy frontend to Vercel

- Import the GitHub repo in Vercel dashboard.
- Set root directory to: `frontend`
- Set environment variable:
  - `NEXT_PUBLIC_API_BASE_URL = https://sentinel-api.onrender.com`
- Deploy.
- Copy the Vercel URL and add it to Render -> `FRONTEND_URL`.

### Step 5 - Smoke test

- Run:
  - `python backend/smoke_test.py https://sentinel-api.onrender.com`

### Step 6 - Demo scenario

The seed script loads a pre-built demo scenario. Open the frontend and walk through:

1. Executive dashboard - supply chain health score 62/100
2. Two pending high-value approvals on the command centre
3. SKU-1001 - stocked out, immediate reorder required
4. Supplier SUP-001 at Critical risk - typhoon + port congestion
5. Approve the reorder - watch the audit trail update in real time

### Free tier limits to be aware of

- Render free tier sleeps after 15 minutes of inactivity - first request after sleep takes about 30 seconds. For demos, open the health check URL 2 minutes before presenting.
- Supabase free tier has 500MB storage and pauses after 1 week of inactivity.
- Vercel free tier has no meaningful limits for a project this size.
