<<<<<<< HEAD
# Nestly — Smart Residential Community Management & Concierge Platform

Nestly is a role-based residential community web platform powered by a central **Community Orchestrator** and four specialist agents (Maintenance, Visitor & Security, Grocery Procurement, and Facility Booking).  
**Core architecture rule:** the LLM proposes actions; **FastAPI** authenticates, authorizes, validates, and executes them; **Supabase PostgreSQL + RLS** records verified state.

---

## Current Status: MVP Complete (Weeks 1–8)

Implemented features:
- **Role-based Authentication & Isolation**: Supabase Auth JWT validation via FastAPI (`GET /api/me`, `PATCH /api/profile`), PostgreSQL Row-Level Security (`resident`, `admin`, `security`, `technician`).
- **Community Orchestrator & Specialist Agents** (`POST /api/agent/execute`, `GET /api/agent/executions`, `GET /api/agent/metrics`): Gemini JSON planning with deterministic fallback, allowlisted typed `ToolRegistry`, idempotency caching, secret scrubbing, bounded retries, and strict human-approval gates.
- **Maintenance & Complaints**: Complaint submission, advisory AI classification (`POST /api/complaints/{id}/classify`), skill/workload-ranked eligible technician lookup (`GET /api/technicians/eligible`), work-order dispatch & lifecycle progression, and resolution confirmation (`POST /api/complaints/{id}/confirm-resolution`).
- **Visitor & Security Gate**: Expected visitor registration, explicit host resident approval/rejection, and security entry/exit validation (`403 VISITOR_NOT_AUTHORIZED` when pending/rejected/expired).
- **Grocery Demand & Group Procurement**: Unit-normalized aggregation (`g -> kg`, `ml -> liter`) with mismatch warnings, demo/real labeled vendor comparison (`GET /api/vendors/compare`), admin proposals, resident share approvals, and price-change approval invalidation.
- **Facility Booking & Notifications**: Conflict-checked booking with Postgres exclusion constraints, in-app notifications, simulated `email_sink` reminders (`POST /api/bookings/{id}/reminder`), and admin audit logs (`GET /api/audit-logs`).

See [`docs/architecture.md`](docs/architecture.md) and [`docs/demo-script.md`](docs/demo-script.md).

---

## Repository Layout

```text
Nestly/
├── backend/
│   ├── app/
│   │   ├── agents/             # CommunityOrchestrator, ToolRegistry, AgentState
│   │   ├── api/routes/         # health, auth, complaints, maintenance, visitors, grocery, facilities, notifications, agents
│   │   ├── core/               # config, security, error handling
│   │   ├── database/           # Supabase client, mappers & repository layer
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Business rules, notifications & authorization checks
│   ├── scripts/seed_demo.py      # Demo auth users, profiles & apartments seeder
│   ├── scripts/seed_community.py # Facilities, notices, contacts, deliveries & grocery catalog seeder
│   ├── tests/                  # 26 pytest happy-path, failure-path & authorization tests
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/         # AgentConciergePanel, NotificationsPanel, Complaint*, Maintenance*, Visitors*, Grocery*, Facilities*, Profile*
│   │   ├── lib/                # Supabase client & FastAPI API client
│   │   └── types/              # TypeScript interfaces
│   └── .env.example
├── supabase/
│   ├── setup.sql               # Single combined script (all 25 tables + triggers + RLS policies)
│   ├── schema.sql              # Complete domain-organized PostgreSQL schema
│   ├── rls.sql                 # Complete Row-Level Security policies & helpers
│   └── seed.sql                # Base apartments seed data
└── docs/
    ├── architecture.md
    ├── demo-script.md
    └── sprint1-notes.md
```

---

## Prerequisites

- **Node.js** 20+ & **npm**
- **Python** 3.12+
- A **Supabase** project (URL, anon key, and service-role key)

---

## 1. Supabase Database & Auth Setup

1. Open your Supabase project → **SQL Editor**.
2. Run [`supabase/setup.sql`](supabase/setup.sql) (applies the complete schema from [`supabase/schema.sql`](supabase/schema.sql) and all Row-Level Security policies from [`supabase/rls.sql`](supabase/rls.sql) in a single step).
3. After configuring `backend/.env`, run both seeders:
   - `./.venv/bin/python scripts/seed_demo.py`
   - `./.venv/bin/python scripts/seed_community.py`

---

## 2. Environment Variables (Never Commit `.env`)

### Backend (`backend/.env`)
```bash
cp backend/.env.example backend/.env
```
Fill in:
- `SUPABASE_URL` — Project URL (`https://<project-ref>.supabase.co`)
- `SUPABASE_ANON_KEY` — Public anon key
- `SUPABASE_SERVICE_ROLE_KEY` — Service role key (kept **strictly on the backend**, never in React)
- `CORS_ORIGINS` — `http://localhost:5173,http://127.0.0.1:5173`
- `GEMINI_API_KEY` — Optional in Sprint 1 (used starting Week 3)

### Frontend (`frontend/.env`)
```bash
cp frontend/.env.example frontend/.env
```
Fill in:
- `VITE_SUPABASE_URL` — Project URL
- `VITE_SUPABASE_ANON_KEY` — Public anon key (never put `SUPABASE_SERVICE_ROLE_KEY` here)
- `VITE_API_BASE_URL` — `http://localhost:8000`

---

## 3. Seed Fictional Demo Community (Recommended)

Once `backend/.env` is populated and migrations are applied:

```bash
cd backend
./.venv/bin/python scripts/seed_demo.py
```

This creates demo accounts (default password `NestlyDemo123!`, configurable via `DEMO_USER_PASSWORD`):
- `resident1@nestly.local` (`resident`, Block A · Unit 101)
- `resident2@nestly.local` (`resident`, Block B · Unit 201)
- `admin@nestly.local` (`admin`)
- `security@nestly.local` (`security`)
- `tech1@nestly.local` (`technician`)

---

## 4. Exact Commands to Run Locally

### Start Backend (FastAPI)
```bash
cd backend
./.venv/bin/python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Health check: `http://localhost:8000/health`
- Swagger / OpenAPI docs: `http://localhost:8000/docs`

### Start Frontend (React + Vite + Tailwind)
```bash
cd frontend
npm run dev
```
- App URL: `http://localhost:5173`

---

## 5. Running Tests & Checks

### Backend Tests (`pytest`)
```bash
cd backend
./.venv/bin/python -m pytest -v
```

### Frontend Type-Check & Build
```bash
cd frontend
npm run lint
npm run build
```
=======
# project-X
residential agent
>>>>>>> 5b7ae9f196e2b4849fd5c84f36a7b4206a33b9a7
# Nestly
