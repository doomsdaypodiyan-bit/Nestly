# Week 2 Progress Notes — Core Backend & Role-Based UI

## Week 2 Goal
Implement CRUD/service APIs, Pydantic schemas, SQL migrations + RLS, and role-based UI screens for all four Nestly feature domains (Maintenance, Visitors & Security, Grocery & Procurement, Facility Booking) without requiring AI yet.

## Implemented Components
1. **Database & RLS (`supabase/migrations/`)**
   - `003_week2_core_domains.sql`: `work_orders`, `visitors`, `visitor_approvals`, `visitor_entry_logs`, `grocery_requests`, `vendors`, `vendor_quotes`, `group_orders`, `group_order_items`, `order_participants`, `facilities`, and `bookings` (with `btree_gist` exclusion constraint `excl_bookings_no_overlap` preventing double bookings at the database level).
   - `004_week2_rls.sql`: Least-privilege RLS policies across all 12 tables.
   - `backend/scripts/seed_week2.py`: Idempotent seeder for 3 facilities, 2 clearly labeled demo vendors + quotes (`source_type='demo'`), sample visitor, grocery request, group order proposal, and booking.

2. **FastAPI Backend (`backend/app/`)**
   - Shared authorization & apartment helpers in `services/common.py`.
   - Thin route handlers + domain services across `auth.py`, `complaints.py`, `maintenance.py`, `visitors.py`, `grocery.py`, and `facilities.py`.
   - Server-enforced rules: resident-only visitor/order approvals, security-only gate check-in/out after verified approval, admin-only work-order dispatch, valid work-order state transitions, and facility hours/duration/overlap checks.

3. **Role-Based React UI (`frontend/src/`)**
   - Shared tab navigation and overview cards in `App.tsx`.
   - Domain panels: `ComplaintForm`/`ComplaintList`, `MaintenancePanel`, `VisitorsPanel`, `GroceryPanel` (clearly displaying `demo` quote labels), `FacilitiesPanel`, and `ProfilePanel`.
