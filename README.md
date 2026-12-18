# Nestly — Smart Residential Community Management & Concierge Platform

Nestly is a role-based residential community web platform powered by a central **Community Orchestrator** and four specialist agents (Maintenance, Visitor & Security, Grocery Procurement, and Facility Booking).  
**Core architecture rule:** the LLM proposes actions; **FastAPI** authenticates, authorizes, validates, and executes them; **Supabase PostgreSQL + RLS** records verified state.

---

## Current Status: Sprint 1 (Week 1 Vertical Slice)

Completed in Sprint 1:
- React + TypeScript + Vite + Tailwind CSS app shell (`frontend/`)
- FastAPI backend (`backend/`) with modular `api/routes`, `schemas`, `services`, `database`, and `tests`
- Supabase SQL migrations (`supabase/migrations/001_sprint1_schema.sql`, `002_sprint1_rls.sql`) and seed script (`supabase/seed.sql` + `backend/scripts/seed_demo.py`)
- Supabase Auth integration with server-validated role resolution (`GET /api/me`, `GET /api/profile`)
- Complaint submission & retrieval vertical slice (`POST /api/complaints`, `GET /api/complaints`, `GET /api/complaints/{id}`)
- Automated API & cross-user authorization test suite (`pytest`)

---

## Repository Layout

```text
Nestly/
├── backend/
│   ├── app/
│   │   ├── api/routes/         # health, auth (/api/me), complaints
│   │   ├── core/               # config, security, error handling
│   │   ├── database/           # Supabase client & repository layer
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Business rules & authorization checks
│   ├── scripts/seed_demo.py    # Idempotent demo user & sample data seeder
│   ├── tests/                  # pytest API & authorization tests
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/         # Navbar, AuthForm, ComplaintForm, ComplaintList
│   │   ├── lib/                # Supabase client & FastAPI API client
│   │   └── types/              # TypeScript interfaces
│   └── .env.example
├── supabase/
│   ├── migrations/
│   │   ├── 001_sprint1_schema.sql
│   │   └── 002_sprint1_rls.sql
│   └── seed.sql
└── docs/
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
2. Run [`supabase/migrations/001_sprint1_schema.sql`](supabase/migrations/001_sprint1_schema.sql) to create `profiles`, `apartments`, `resident_apartments`, `technicians`, `complaints`, indexes, and the `handle_new_user` trigger.
3. Run [`supabase/migrations/002_sprint1_rls.sql`](supabase/migrations/002_sprint1_rls.sql) to enable Row-Level Security (RLS) policies and role-escalation protection.
4. *(Optional)* Run [`supabase/seed.sql`](supabase/seed.sql) for the fictional apartments, or run `backend/scripts/seed_demo.py` after configuring `backend/.env` (step 2) to seed apartments, demo Auth users, profiles, and sample complaints in one step.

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
