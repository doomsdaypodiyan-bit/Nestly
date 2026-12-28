# Nestly Architecture & Multi-Agent System Design

Nestly (**Astute Community Agent**) is a **tool-mediated, workflow-driven, multi-agent residential community management platform** deployed on **Vercel** (React 18 + Vite), **Render** (Python FastAPI), and **Supabase** (PostgreSQL + Auth + Row-Level Security + Realtime).

- **AI proposes actions** (intent routing, slot recommendations, demand analysis, anomaly scans, and advisory classification).
- **FastAPI authenticates, authorizes, validates, and executes** every business action strictly through allowlisted typed tools (`ToolRegistry`) wrapping domain services.
- **Human-in-the-loop checkpoints** are enforced server-side: AI can never approve visitor gate entry on behalf of a resident or finalize supplier bulk grocery purchases without explicit administrator approval.

---

## 1. System Boundary & Production Topology

```mermaid
flowchart LR
  UI["React 18 + Vite (Vercel)"] -->|"Bearer JWT (Supabase Auth)"| API["FastAPI Backend (Render)"]
  UI <-->|"Realtime Notifications"| SB["Supabase Auth + Postgres + RLS"]
  API -->|"Token Verify & Service/Scoped Queries"| SB
  API -->|"Intent Planning (Gemini JSON / Deterministic Fallback)"| Orch["CommunityOrchestrator"]
  Orch -->|"Admin Agent Guard + Allowlisted Tools"| Reg["ToolRegistry"]
  Reg -->|"Role, Ownership & State Validation"| Svc["Domain Services & Workflow Engine"]
  Svc --> DB["PostgreSQL State + Audit + Agent Execution Logs"]
```

---

## 2. Six Specialist Agents & Orchestration

`CommunityOrchestrator` routes requests across six domain agents managed via `ai_agents` (canonical defaults auto-seeded on lookup if empty):

1. **Resident Agent (`resident_agent`)**: Retrieves resident profile, household counts, bookings (`get_resident_bookings`), deliveries (`get_resident_deliveries`), and community notices/events/contacts (`get_community_overview`).
2. **Security Agent (`security_agent` / `visitor_agent`)**: Registers visitors with category inference (`register_visitor`), scans for expired check-ins/rejected retries/stale parcels (`check_visitor_anomalies`), and files incident alerts (`report_security_incident`). AI visitor-approval attempts return `blocked` (`TOOL_NOT_ALLOWLISTED`).
3. **Booking Agent (`booking_agent` / `facility_agent`)**: Discovers facilities (`list_facilities`), recommends open time slots (`recommend_facility_slots`), prevents overlapping reservations (`create_booking`), and cancels eligible bookings (`cancel_booking`).
4. **Grocery Agent (`grocery_agent` / `procurement_agent`)**: Aggregates open demand (`calculate_group_quantity`), analyzes bulk savings (`analyze_grocery_demand`), creates admin-gated group campaigns (`recommend_group_purchases`, `create_group_campaign`), manages resident participation (`join_group_purchase`), and compares vendor quotes (`compare_vendor_prices`).
5. **Maintenance Agent (`maintenance_agent`)**: Submits complaints with rule-based category/priority (`create_complaint`), suggests classification (`classify_complaint`), ranks technicians (`get_available_technicians`), dispatches work orders (`assign_technician`), retrieves technician assignments (`get_work_orders`), and updates repair progress (`update_ticket_status`).
6. **Notification Agent (`notification_agent`)**: Reads unread alerts (`get_notifications`), marks notifications read (`mark_notifications_read`), and dispatches deduplicated in-app / Realtime / email-sink alerts (`notify_resident`).

---

## 3. Role-Isolated Authentication & Workflow Engine

- **Entity Login Slides**: The opening `/` role selector navigates to role-isolated slides (`/login/resident`, `/login/security`, `/login/admin`, `/login/technician`), verifying the caller's server-assigned role via `/api/me` before opening a workspace.
- **Event-Driven Workflows**: Triggers (`visitor_registered`, `visitor_approved`, `booking_created`, `booking_cancelled`, `grocery_order_placed`, `group_purchase_target_reached`, `complaint_submitted`, `ticket_assigned`, `ticket_completed`, `emergency_incident_reported`) record step traces in `workflow_executions` and `workflow_execution_steps`, supporting idempotency keys, retries, cancellations, and admin `approval_requests`.
- **Reliability & Security**:
  - `scrub_sensitive()` redacts tokens, secrets, passwords, and API keys before persistence.
  - `Settings` sanitizes quoted/whitespace env strings and supports `CORS_ORIGIN_REGEX` for Vercel preview and production origins.
  - Frontend `requestJson()` performs progressive `GET` retries across transient `502`/`503`/`504` responses during Render Free Tier wake-ups.
