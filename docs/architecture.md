# Nestly Architecture & Workflow Design

Nestly follows a **tool-mediated, backend-authorized multi-agent architecture**:

- **AI proposes actions** (intent classification, slot extraction, advisory priority/category suggestions).
- **FastAPI authenticates, authorizes, validates, and executes** every business operation via allowlisted typed tools (`ToolRegistry`) wrapping domain services.
- **PostgreSQL + Supabase Auth + Row-Level Security (RLS)** hold the authoritative state of record (`apartments`, `profiles`, `complaints`, `work_orders`, `visitors`, `grocery_requests`, `group_orders`, `facilities`, `bookings`, `notifications`, `agent_execution_logs`, `audit_logs`, `idempotency_records`).
- **Agents never invent outcomes** and cannot bypass human-approval gates for visitor entry or procurement orders.

---

## 1. System Boundary

```mermaid
flowchart LR
  UI["React 18 + Vite UI"] -->|"Bearer JWT (Supabase Auth)"| API["FastAPI Backend"]
  API -->|"Token Verification & Scoped Queries"| Auth["Supabase Auth + Postgres RLS"]
  API -->|"Natural Language Planning (JSON / Fallback)"| Orch["CommunityOrchestrator"]
  Orch -->|"Allowlisted Tools Only"| Reg["ToolRegistry"]
  Reg -->|"Validates Role, Ownership & State"| Svc["Domain Services"]
  Svc --> DB["PostgreSQL State + Audit + Execution Logs"]
```

---

## 2. Core Multi-Agent Workflows

### Workflow 1: Maintenance & Complaint Management
1. Resident submits a complaint (`POST /api/complaints` or Concierge `"Kitchen sink pipe is leaking..."`).
2. `maintenance_agent` runs `create_complaint` followed by advisory `classify_complaint` (`POST /api/complaints/{id}/classify`), saving `ai_suggested_category`, `ai_suggested_priority`, `ai_confidence`, and `ai_reason` without mutating operational `status`.
3. Admin views eligible available technicians ranked by skill match & active workload (`GET /api/technicians/eligible`) and assigns a work order (`POST /api/work-orders`).
4. Technician progresses `assigned -> in_progress -> resolved` (`PATCH /api/work-orders/{id}/status`).
5. Resident/Admin confirms resolution (`POST /api/complaints/{id}/confirm-resolution`), closing the complaint and recording an audit + notification entry.

### Workflow 2: Visitor & Security Management
1. Security or Resident registers an expected visitor (`POST /api/visitors` or `register_visitor` tool), creating a `pending` visitor record and sending `visitor_approval_requested` to unit residents.
2. **Human-Approval Gate**: `ToolRegistry` deliberately omits any AI visitor-approval tool. Attempting `"Approve visitor ..."` via AI returns `blocked` (`TOOL_NOT_ALLOWLISTED`). Gate entry (`POST /api/visitors/{id}/entry`) checks `status == 'approved'` and non-expired window; pending/rejected/expired visitors receive `403 VISITOR_NOT_AUTHORIZED`.
3. Host resident approves (`POST /api/visitors/{id}/approval`), after which Security logs `entry` and `exit`.

### Workflow 3: Grocery Demand & Group Procurement
1. Residents submit grocery needs (`POST /api/grocery-requests`).
2. `GET /api/grocery-requests/aggregate` (`calculate_group_quantity`) normalizes compatible units (`g -> kg`, `ml -> liter`) and flags unit mismatches (`unit_mismatches`).
3. `GET /api/vendors/compare` (`compare_vendor_prices`) compares timestamped quotes explicitly labeled `source_type='demo'` or `'real'`.
4. Admin publishes a proposal (`POST /api/group-orders/propose`).
5. **Human-Approval & Price-Change Gate**: Each resident explicitly approves/rejects their own share (`POST /api/group-orders/{id}/approval`). Attempting `PATCH /api/group-orders/{id}/status` with `placed` before full approval fails with `403 ORDER_NOT_APPROVED`. Adjusting the estimate (`PATCH /api/group-orders/{id}/price`) invalidates all previous approvals back to `pending`.

### Workflow 4: Community Facility Booking
1. Resident checks availability (`GET /api/facilities/{id}/availability?date=YYYY-MM-DD`).
2. `POST /api/bookings` enforces UTC opening hours, maximum booking duration, and overlap exclusion (backed by Postgres `EXCLUDE USING gist` in [`003_week2_core_domains.sql`](../supabase/migrations/003_week2_core_domains.sql)).
3. Booking confirmation emits both `in_app` and simulated `email_sink` notifications (`POST /api/bookings/{id}/reminder` triggers an explicit reminder).

---

## 3. Reliability, Security & Evaluation Metrics

- **Idempotency**: Write tools accept `idempotency_key` scoped per `(actor_id, tool_name, key)` in `idempotency_records`.
- **Bounded Retries**: Only `retryable=True` failures (e.g., transient `>=500` errors) retry up to 2 extra attempts.
- **Secret Scrubbing**: `scrub_sensitive()` redacts keys containing `password`, `token`, `secret`, `key`, `authorization`, or `service_role` before writing `agent_execution_logs`.
- **LLM Fallback**: When `GEMINI_API_KEY` is absent or unavailable, `CommunityOrchestrator` deterministically plans verified workflows (`llm_mode='deterministic_fallback'`).
- **Evaluation Metrics (`GET /api/agent/metrics`)**: Computes `workflow_completion_rate`, `tool_execution_success_rate`, `approval_enforcement_blocks`, and `median_latency_ms` from persisted execution traces.

## 4. Known MVP Scope & Honest Disclosures

- Seeded grocery vendor quotes (`source_type='demo'`) and outbound email notifications (`channel='email_sink'`, `delivery_status='simulated_sink'`) are explicitly labeled simulated/demo capabilities for academic honesty and zero-cost local deployment.
- Automated `pytest` verification runs against `InMemoryTestRepository` with mocked token verification (`FakeTokenVerifier`) so tests remain fast, offline-safe, and repeatable; live persistence and RLS require running the SQL migrations in Supabase.
