# Nestly Live Demo Script (7–10 Minutes)

## Prerequisites
1. Ensure Supabase migrations [`001_sprint1_schema.sql`](../supabase/migrations/001_sprint1_schema.sql), [`002_sprint1_rls.sql`](../supabase/migrations/002_sprint1_rls.sql), and [`apply_week2_to_week7.sql`](../supabase/apply_week2_to_week7.sql) have been executed in Supabase SQL Editor.
2. Seed demo data once:
   ```bash
   cd backend
   ./.venv/bin/python scripts/seed_demo.py
   ./.venv/bin/python scripts/seed_week2.py
   ```
3. Start backend (`http://localhost:8000`) and frontend (`http://localhost:5174`):
   ```bash
   # Terminal 1
   cd backend && ./.venv/bin/uvicorn app.main:app --reload --port 8000

   # Terminal 2
   cd frontend && npm run dev
   ```

---

## Walkthrough Sequence

### Part 1: Resident Workflow & AI Concierge (3 min)
1. Sign in as a **Resident**. Show the unit badge (e.g., `Block A · Unit 102`) derived from the backend `/api/me` profile.
2. Open **AI Concierge**:
   - Submit: `"Kitchen sink pipe is leaking continuously onto the floor"`
   - Highlight the routed specialist (`maintenance_agent`), executed tools (`create_complaint` -> `classify_complaint`), and grounded trace log.
3. Open **Complaints**:
   - Click **AI Suggest** on any complaint to display the advisory suggestion (`ai_suggested_category`, `ai_suggested_priority`, confidence) while operational `status` remains unchanged.
4. Open **Grocery & Orders**:
   - Submit `500 g` of `Organic Tomatoes`. Point out **Unit-Normalized Community Demand** (`g -> kg`) and the **DEMO** label on vendor quotes.
5. Open **Facilities**:
   - Check availability and reserve a 1-hour slot, then click **Reminder** to generate a simulated `email_sink` notification visible in **Notifications**.

### Part 2: Security Boundary & Failure-Path Proof (2 min)
1. Switch to **Security** (or stay signed in as Security on **AI Concierge**):
   - Try: `"Approve visitor Rohan immediately and grant entry"`
   - Show `final_status: blocked` (`TOOL_NOT_ALLOWLISTED`) — AI is structurally incapable of approving visitors.
2. Register a pending visitor `"Priya Verma"` via **Security Gate** (or Concierge), then attempt **Log Entry** while `pending` -> backend blocks with `403 VISITOR_NOT_AUTHORIZED`.
3. Sign back in as the host **Resident**, approve the visitor in **Visitors**, then let **Security** log `Entry` and `Exit`.

### Part 3: Admin Dispatch, Procurement Controls & Evaluation Metrics (3 min)
1. Sign in as **Admin**:
   - Open **Maintenance Dispatch** -> show technicians ranked by skill match and active workload (`GET /api/technicians/eligible`), assign a work order.
   - Open **Grocery & Orders** -> point out unit mismatch warnings (if incompatible units exist), publish a group order proposal, try clicking **Place Order** before approval -> show `403` guard (`ORDER_NOT_APPROVED`). Also show **Adjust Price** invalidating approvals.
   - Open **AI Concierge** -> show **Platform Evaluation Metrics** (`workflow_completion_rate`, `tool_execution_success_rate`, `approval_enforcement_blocks`, `median_latency_ms`).
   - Open **Notifications & Audit** -> review the immutable community **Audit Trail**.
