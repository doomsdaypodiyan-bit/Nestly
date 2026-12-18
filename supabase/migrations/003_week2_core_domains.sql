-- Nestly Week 2 Schema Migration
-- Adds core tables for Maintenance Work Orders, Visitors & Security,
-- Grocery & Group Procurement, and Facility Booking with overlap prevention.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 1. Maintenance: Work Orders
CREATE TABLE IF NOT EXISTS public.work_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    complaint_id UUID NOT NULL REFERENCES public.complaints(id) ON DELETE CASCADE,
    technician_id UUID NOT NULL REFERENCES public.technicians(id) ON DELETE RESTRICT,
    assigned_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'assigned'
        CHECK (status IN ('assigned', 'in_progress', 'resolved', 'closed', 'cancelled')),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    resolved_at TIMESTAMPTZ,
    resolution_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_work_orders_complaint_id ON public.work_orders(complaint_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_technician_id ON public.work_orders(technician_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_status ON public.work_orders(status);

-- Prevent multiple active work orders for the same complaint
CREATE UNIQUE INDEX IF NOT EXISTS uq_work_orders_active_complaint
    ON public.work_orders(complaint_id)
    WHERE status IN ('assigned', 'in_progress');

DROP TRIGGER IF EXISTS trg_work_orders_updated_at ON public.work_orders;
CREATE TRIGGER trg_work_orders_updated_at
    BEFORE UPDATE ON public.work_orders
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- 2. Visitor & Security
CREATE TABLE IF NOT EXISTS public.visitors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    host_apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE CASCADE,
    visitor_name TEXT NOT NULL CHECK (char_length(trim(visitor_name)) >= 2),
    purpose TEXT NOT NULL CHECK (char_length(trim(purpose)) >= 3),
    expected_at TIMESTAMPTZ NOT NULL,
    expiry_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN (
            'pending',
            'approved',
            'rejected',
            'expired',
            'cancelled',
            'checked_in',
            'checked_out'
        )),
    created_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT chk_visitors_window CHECK (expiry_at > expected_at)
);

CREATE INDEX IF NOT EXISTS idx_visitors_host_apartment_id ON public.visitors(host_apartment_id);
CREATE INDEX IF NOT EXISTS idx_visitors_status ON public.visitors(status);
CREATE INDEX IF NOT EXISTS idx_visitors_expected_at ON public.visitors(expected_at DESC);

DROP TRIGGER IF EXISTS trg_visitors_updated_at ON public.visitors;
CREATE TRIGGER trg_visitors_updated_at
    BEFORE UPDATE ON public.visitors
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.visitor_approvals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    visitor_id UUID NOT NULL REFERENCES public.visitors(id) ON DELETE CASCADE,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
    note TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_visitor_approvals_visitor_id ON public.visitor_approvals(visitor_id);

CREATE TABLE IF NOT EXISTS public.visitor_entry_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    visitor_id UUID NOT NULL REFERENCES public.visitors(id) ON DELETE CASCADE,
    guard_profile_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL CHECK (event_type IN ('entry', 'exit')),
    event_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_visitor_entry_logs_visitor_id ON public.visitor_entry_logs(visitor_id);

-- 3. Grocery & Group Procurement
CREATE TABLE IF NOT EXISTS public.grocery_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE RESTRICT,
    product TEXT NOT NULL CHECK (char_length(trim(product)) >= 2),
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL CHECK (char_length(trim(unit)) >= 1),
    requested_for DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'aggregated', 'ordered', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_grocery_requests_resident_id ON public.grocery_requests(resident_id);
CREATE INDEX IF NOT EXISTS idx_grocery_requests_status ON public.grocery_requests(status);

DROP TRIGGER IF EXISTS trg_grocery_requests_updated_at ON public.grocery_requests;
CREATE TRIGGER trg_grocery_requests_updated_at
    BEFORE UPDATE ON public.grocery_requests
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.vendors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    location_area TEXT NOT NULL,
    contact TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'curated_demo',
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.vendor_quotes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id UUID NOT NULL REFERENCES public.vendors(id) ON DELETE CASCADE,
    product TEXT NOT NULL,
    unit TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    availability BOOLEAN NOT NULL DEFAULT TRUE,
    quote_time TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    source_type TEXT NOT NULL DEFAULT 'demo' CHECK (source_type IN ('real', 'demo'))
);

CREATE INDEX IF NOT EXISTS idx_vendor_quotes_vendor_id ON public.vendor_quotes(vendor_id);

CREATE TABLE IF NOT EXISTS public.group_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    proposal_status TEXT NOT NULL DEFAULT 'open_for_approval'
        CHECK (proposal_status IN ('draft', 'open_for_approval', 'approved', 'cancelled')),
    vendor_id UUID NOT NULL REFERENCES public.vendors(id) ON DELETE RESTRICT,
    total_estimate NUMERIC(10, 2) NOT NULL CHECK (total_estimate >= 0),
    approval_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (approval_status IN ('pending', 'approved', 'rejected', 'expired')),
    order_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (order_status IN ('pending', 'placed', 'confirmed', 'dispatched', 'delivered', 'cancelled')),
    source_type TEXT NOT NULL DEFAULT 'demo' CHECK (source_type IN ('real', 'demo')),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

DROP TRIGGER IF EXISTS trg_group_orders_updated_at ON public.group_orders;
CREATE TRIGGER trg_group_orders_updated_at
    BEFORE UPDATE ON public.group_orders
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.group_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_order_id UUID NOT NULL REFERENCES public.group_orders(id) ON DELETE CASCADE,
    product TEXT NOT NULL,
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(10, 2) NOT NULL CHECK (line_total >= 0)
);

CREATE INDEX IF NOT EXISTS idx_group_order_items_order_id ON public.group_order_items(group_order_id);

CREATE TABLE IF NOT EXISTS public.order_participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_order_id UUID NOT NULL REFERENCES public.group_orders(id) ON DELETE CASCADE,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    quantity_share TEXT NOT NULL,
    amount_share NUMERIC(10, 2) NOT NULL CHECK (amount_share >= 0),
    approval_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    approved_at TIMESTAMPTZ,
    CONSTRAINT uq_order_participant UNIQUE (group_order_id, resident_id)
);

CREATE INDEX IF NOT EXISTS idx_order_participants_resident_id ON public.order_participants(resident_id);

-- 4. Facilities & Bookings
CREATE TABLE IF NOT EXISTS public.facilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    capacity INT NOT NULL CHECK (capacity > 0),
    opening_hours JSONB NOT NULL DEFAULT '{"open": "06:00", "close": "22:00"}'::jsonb,
    booking_duration_minutes INT NOT NULL DEFAULT 60 CHECK (booking_duration_minutes > 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    facility_id UUID NOT NULL REFERENCES public.facilities(id) ON DELETE RESTRICT,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    purpose TEXT,
    status TEXT NOT NULL DEFAULT 'confirmed'
        CHECK (status IN ('confirmed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT chk_booking_time_order CHECK (end_at > start_at),
    CONSTRAINT excl_bookings_no_overlap EXCLUDE USING gist (
        facility_id WITH =,
        tstzrange(start_at, end_at, '[)') WITH &&
    ) WHERE (status = 'confirmed')
);

CREATE INDEX IF NOT EXISTS idx_bookings_facility_time ON public.bookings(facility_id, start_at);
CREATE INDEX IF NOT EXISTS idx_bookings_resident_id ON public.bookings(resident_id);

DROP TRIGGER IF EXISTS trg_bookings_updated_at ON public.bookings;
CREATE TRIGGER trg_bookings_updated_at
    BEFORE UPDATE ON public.bookings
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();
