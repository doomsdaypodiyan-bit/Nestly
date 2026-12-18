# Sprint 1 Progress Notes — Nestly

## Sprint Goal
Create a runnable application foundation with a connected Supabase database schema, role-aware authentication foundation, and one verified end-to-end vertical slice: a resident submits a complaint and the backend persists and returns only their permitted records.

## Implemented Components
1. **Database & RLS (`supabase/migrations/`)**
   - `001_sprint1_schema.sql`: `profiles`, `apartments`, `resident_apartments`, `technicians` placeholder, and `complaints` with foreign keys, check constraints, UTC timestamps, `updated_at` trigger, and `handle_new_user()` trigger that always defaults new signups to `resident`.
   - `002_sprint1_rls.sql`: `SECURITY DEFINER` helpers (`current_user_role()`, `is_active_resident_of()`), role-escalation prevention trigger, and least-privilege RLS policies across all 5 tables.
   - `seed.sql` + `backend/scripts/seed_demo.py`: Fictional community ("Nestly Residences") seed data.

2. **Backend (`backend/`)**
   - `GET /health`: Service and Supabase configuration status.
   - `GET /api/me` & `GET /api/profile`: Verifies Supabase Bearer JWT, fetches server-authoritative `profiles.role` and active `resident_apartments`.
   - `POST /api/complaints`: Validates input via Pydantic (`extra="forbid"` rejects spoofed `resident_id`/`status`), checks active apartment membership, forces `resident_id = current_user.id` and `status = "submitted"`.
   - `GET /api/complaints` & `GET /api/complaints/{id}`: Enforces resident-level isolation (403 on cross-resident lookup), allows admin overview, and blocks `security`/`technician` roles from resident complaint endpoints.

3. **Frontend (`frontend/`)**
   - React + TypeScript + Vite + Tailwind CSS v4 shell.
   - Supabase Auth sign-in/sign-up (`AuthForm`), role-aware header (`Navbar`), resident complaint submission form (`ComplaintForm`), and complaint list (`ComplaintList`) with loading, empty, validation, and error states.

## Sprint 1 Acceptance Checklist Status
- [x] Frontend and backend start commands documented in `README.md`.
- [x] Supabase connection configured via `.env` without exposing `SUPABASE_SERVICE_ROLE_KEY` in React.
- [x] Authentication identifies the signed-in user via Supabase Auth JWT.
- [x] Role and record access enforced by backend service layer and Supabase RLS.
- [x] Initial tables, RLS migrations, and seed scripts saved in `supabase/`.
- [x] Resident complaint submission and retrieval vertical slice implemented.
- [x] Automated API and cross-user authorization tests passing (`pytest`).
- [ ] Live Supabase smoke test pending project URL/keys in `.env` and applying migrations.
