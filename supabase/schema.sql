-- ============================================================================
-- Nestly — Complete Database Schema (PostgreSQL / Supabase)
-- Unified domain-organized schema covering all 25 tables, indexes, and triggers.
-- Safe to run on both a fresh database and an existing Nestly database.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Shared trigger functions
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    NEW.updated_at = timezone('utc', now());
    RETURN NEW;
END;
$$;

-- ============================================================================
-- 1. IDENTITY, APARTMENTS & HOUSEHOLD (Resident Portal)
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT,
    role TEXT NOT NULL DEFAULT 'resident',
    status TEXT NOT NULL DEFAULT 'active',
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    profile_completed BOOLEAN NOT NULL DEFAULT TRUE,
    invited_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    invited_role TEXT,
    status_reason TEXT,
    reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    display_name TEXT NOT NULL,
    phone TEXT,
    avatar_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS email TEXT,
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active',
    ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS profile_completed BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS invited_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS invited_role TEXT,
    ADD COLUMN IF NOT EXISTS status_reason TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS avatar_url TEXT,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now());

DO $$
DECLARE
    con_name TEXT;
BEGIN
    SELECT c.conname INTO con_name
    FROM pg_constraint c
    JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
    WHERE c.conrelid = 'public.profiles'::regclass
      AND c.contype = 'c'
      AND a.attname = 'role'
    LIMIT 1;
    IF con_name IS NOT NULL THEN
        EXECUTE format('ALTER TABLE public.profiles DROP CONSTRAINT %I', con_name);
    END IF;
END $$;

UPDATE public.profiles SET role = 'maintenance' WHERE role = 'technician';

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_role_check,
    ADD CONSTRAINT profiles_role_check
        CHECK (role IN ('resident', 'admin', 'security', 'maintenance'));

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_status_check,
    ADD CONSTRAINT profiles_status_check
        CHECK (status IN ('pending', 'active', 'rejected', 'suspended', 'deactivated'));

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_invited_role_check,
    ADD CONSTRAINT profiles_invited_role_check
        CHECK (invited_role IS NULL OR invited_role IN ('security', 'maintenance', 'admin'));

CREATE INDEX IF NOT EXISTS idx_profiles_role ON public.profiles(role);
CREATE INDEX IF NOT EXISTS idx_profiles_status ON public.profiles(status);

CREATE TABLE IF NOT EXISTS public.staff_invitations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL,
    invited_role TEXT NOT NULL CHECK (invited_role IN ('security', 'maintenance')),
    display_name TEXT,
    skills TEXT[] NOT NULL DEFAULT '{}',
    invited_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'invited'
        CHECK (status IN ('invited', 'registered', 'revoked')),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (timezone('utc', now()) + interval '7 days'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_staff_invitations_email_lower
    ON public.staff_invitations(lower(email));

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_invite RECORD;
    v_role TEXT := 'resident';
    v_status TEXT := 'active';
    v_profile_completed BOOLEAN := TRUE;
    v_invited_by UUID := NULL;
    v_invited_role TEXT := NULL;
    v_display_name TEXT;
    v_avatar_url TEXT;
    v_email_verified BOOLEAN := (NEW.email_confirmed_at IS NOT NULL);
BEGIN
    v_display_name := COALESCE(
        NULLIF(trim(NEW.raw_user_meta_data ->> 'display_name'), ''),
        NULLIF(trim(NEW.raw_user_meta_data ->> 'full_name'), ''),
        NULLIF(trim(NEW.raw_user_meta_data ->> 'name'), ''),
        split_part(COALESCE(NEW.email, 'resident'), '@', 1)
    );
    v_avatar_url := COALESCE(
        NULLIF(trim(NEW.raw_user_meta_data ->> 'avatar_url'), ''),
        NULLIF(trim(NEW.raw_user_meta_data ->> 'picture'), '')
    );

    IF NEW.email IS NOT NULL THEN
        SELECT id, invited_role, invited_by, display_name, skills
        INTO v_invite
        FROM public.staff_invitations
        WHERE lower(email) = lower(NEW.email)
          AND status = 'invited'
          AND expires_at > timezone('utc', now())
        ORDER BY created_at DESC
        LIMIT 1;

        IF FOUND THEN
            v_role := v_invite.invited_role;
            v_status := 'pending';
            v_profile_completed := FALSE;
            v_invited_by := v_invite.invited_by;
            v_invited_role := v_invite.invited_role;
            IF NULLIF(trim(COALESCE(v_invite.display_name, '')), '') IS NOT NULL
               AND NULLIF(trim(COALESCE(NEW.raw_user_meta_data ->> 'display_name', '')), '') IS NULL THEN
                v_display_name := trim(v_invite.display_name);
            END IF;
        END IF;
    END IF;

    INSERT INTO public.profiles (
        id,
        email,
        role,
        status,
        email_verified,
        profile_completed,
        invited_by,
        invited_role,
        display_name,
        avatar_url
    )
    VALUES (
        NEW.id,
        NEW.email,
        v_role,
        v_status,
        v_email_verified,
        v_profile_completed,
        v_invited_by,
        v_invited_role,
        v_display_name,
        v_avatar_url
    )
    ON CONFLICT (id) DO NOTHING;

    IF v_invite.id IS NOT NULL THEN
        UPDATE public.staff_invitations
        SET status = 'registered',
            updated_at = timezone('utc', now())
        WHERE id = v_invite.id;

        IF v_role = 'maintenance' THEN
            INSERT INTO public.technicians (profile_id, skills, availability_status, active)
            VALUES (NEW.id, COALESCE(v_invite.skills, '{}'), 'available', FALSE)
            ON CONFLICT (profile_id) DO NOTHING;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.handle_auth_user_updated()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    UPDATE public.profiles
    SET email = COALESCE(NEW.email, email),
        email_verified = (NEW.email_confirmed_at IS NOT NULL),
        updated_at = timezone('utc', now())
    WHERE id = NEW.id;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_user();

DROP TRIGGER IF EXISTS on_auth_user_updated ON auth.users;
CREATE TRIGGER on_auth_user_updated
    AFTER UPDATE OF email_confirmed_at, email ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_auth_user_updated();

REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.handle_auth_user_updated() FROM PUBLIC, anon, authenticated;

CREATE TABLE IF NOT EXISTS public.apartments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    block TEXT NOT NULL,
    unit_number TEXT NOT NULL,
    floor_number INTEGER,
    status TEXT NOT NULL DEFAULT 'occupied'
        CHECK (status IN ('occupied', 'vacant', 'maintenance')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_apartments_block_unit UNIQUE (block, unit_number)
);

ALTER TABLE public.apartments
    ADD COLUMN IF NOT EXISTS floor_number INTEGER;

UPDATE public.apartments
SET floor_number = GREATEST(
    1,
    COALESCE(NULLIF(regexp_replace(unit_number, '[^0-9]', '', 'g'), '')::INTEGER / 100, 1)
)
WHERE floor_number IS NULL;

CREATE TABLE IF NOT EXISTS public.resident_apartments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE CASCADE,
    relationship TEXT NOT NULL DEFAULT 'owner'
        CHECK (relationship IN ('owner', 'tenant', 'family')),
    active_from TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    active_to TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_resident_apartments_resident
    ON public.resident_apartments(resident_id);
CREATE INDEX IF NOT EXISTS idx_resident_apartments_apartment
    ON public.resident_apartments(apartment_id);

CREATE TABLE IF NOT EXISTS public.family_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID REFERENCES public.apartments(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL CHECK (char_length(trim(full_name)) >= 2),
    relationship TEXT NOT NULL
        CHECK (relationship IN ('spouse', 'child', 'parent', 'sibling', 'other')),
    age INTEGER CHECK (age IS NULL OR (age >= 0 AND age <= 120)),
    phone TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_family_members_resident_id
    ON public.family_members(resident_id);

-- ============================================================================
-- 2. COMMUNITY INFORMATION (Notices, Events & Contacts)
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.community_notices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL CHECK (char_length(trim(title)) >= 3),
    content TEXT NOT NULL CHECK (char_length(trim(content)) >= 5),
    category TEXT NOT NULL DEFAULT 'general'
        CHECK (category IN ('general', 'maintenance', 'security', 'billing', 'urgent')),
    pinned BOOLEAN NOT NULL DEFAULT FALSE,
    published_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_community_notices_created
    ON public.community_notices(pinned DESC, created_at DESC);

CREATE TABLE IF NOT EXISTS public.community_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL CHECK (char_length(trim(title)) >= 3),
    description TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL,
    event_date TIMESTAMPTZ NOT NULL,
    organizer TEXT NOT NULL DEFAULT 'Community Management',
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_community_events_date
    ON public.community_events(event_date ASC);

CREATE TABLE IF NOT EXISTS public.community_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    department TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT,
    availability TEXT NOT NULL DEFAULT '24/7',
    is_emergency BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- ============================================================================
-- 3. MAINTENANCE & WORK ORDERS
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.technicians (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    skills TEXT[] NOT NULL DEFAULT '{}',
    availability_status TEXT NOT NULL DEFAULT 'available'
        CHECK (availability_status IN ('available', 'busy', 'offline')),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.complaints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE RESTRICT,
    category TEXT NOT NULL
        CHECK (category IN (
            'plumbing', 'electrical', 'hvac', 'cleaning',
            'security', 'elevator', 'common_area', 'other'
        )),
    description TEXT NOT NULL CHECK (char_length(trim(description)) >= 10),
    priority TEXT NOT NULL DEFAULT 'medium'
        CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    ai_suggested_priority TEXT
        CHECK (ai_suggested_priority IS NULL OR ai_suggested_priority IN ('low', 'medium', 'high', 'urgent')),
    ai_suggested_category TEXT,
    ai_confidence NUMERIC(4,3),
    ai_reason TEXT,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN (
            'submitted', 'triaged', 'assigned', 'in_progress',
            'resolved', 'closed', 'rejected'
        )),
    image_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    resolution_confirmed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    resolution_confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

ALTER TABLE public.complaints
    ADD COLUMN IF NOT EXISTS ai_suggested_category TEXT,
    ADD COLUMN IF NOT EXISTS ai_confidence NUMERIC(4,3),
    ADD COLUMN IF NOT EXISTS ai_reason TEXT,
    ADD COLUMN IF NOT EXISTS resolution_confirmed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS resolution_confirmed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS image_urls JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE INDEX IF NOT EXISTS idx_complaints_resident_id ON public.complaints(resident_id);
CREATE INDEX IF NOT EXISTS idx_complaints_apartment_id ON public.complaints(apartment_id);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON public.complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_created_at ON public.complaints(created_at DESC);

DROP TRIGGER IF EXISTS trg_complaints_updated_at ON public.complaints;
CREATE TRIGGER trg_complaints_updated_at
    BEFORE UPDATE ON public.complaints
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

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

CREATE UNIQUE INDEX IF NOT EXISTS uq_work_orders_active_complaint
    ON public.work_orders(complaint_id)
    WHERE status IN ('assigned', 'in_progress');

DROP TRIGGER IF EXISTS trg_work_orders_updated_at ON public.work_orders;
CREATE TRIGGER trg_work_orders_updated_at
    BEFORE UPDATE ON public.work_orders
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 4. SECURITY PORTAL (Visitors, Approvals, Gate Logs, Deliveries & Alerts)
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.visitors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    host_apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE CASCADE,
    visitor_name TEXT NOT NULL CHECK (char_length(trim(visitor_name)) >= 2),
    mobile_number TEXT,
    visitor_category TEXT NOT NULL DEFAULT 'guest'
        CHECK (visitor_category IN ('guest', 'delivery', 'cab', 'service_provider', 'other')),
    resident_name TEXT,
    purpose TEXT NOT NULL CHECK (char_length(trim(purpose)) >= 3),
    vehicle_number TEXT,
    photo_url TEXT,
    entry_reference TEXT,
    expected_at TIMESTAMPTZ NOT NULL,
    expiry_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN (
            'pending', 'approved', 'rejected', 'expired',
            'cancelled', 'checked_in', 'checked_out'
        )),
    checked_in_at TIMESTAMPTZ,
    checked_out_at TIMESTAMPTZ,
    created_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT chk_visitors_window CHECK (expiry_at > expected_at)
);

ALTER TABLE public.visitors
    ADD COLUMN IF NOT EXISTS mobile_number TEXT,
    ADD COLUMN IF NOT EXISTS visitor_category TEXT NOT NULL DEFAULT 'guest'
        CHECK (visitor_category IN ('guest', 'delivery', 'cab', 'service_provider', 'other')),
    ADD COLUMN IF NOT EXISTS resident_name TEXT,
    ADD COLUMN IF NOT EXISTS vehicle_number TEXT,
    ADD COLUMN IF NOT EXISTS photo_url TEXT,
    ADD COLUMN IF NOT EXISTS entry_reference TEXT,
    ADD COLUMN IF NOT EXISTS checked_in_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS checked_out_at TIMESTAMPTZ;

UPDATE public.visitors
SET entry_reference = 'NST-' || upper(substr(replace(id::text, '-', ''), 1, 6))
WHERE entry_reference IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_visitors_entry_reference
    ON public.visitors(entry_reference)
    WHERE entry_reference IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_visitors_host_apartment_id ON public.visitors(host_apartment_id);
CREATE INDEX IF NOT EXISTS idx_visitors_status ON public.visitors(status);
CREATE INDEX IF NOT EXISTS idx_visitors_category ON public.visitors(visitor_category);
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

CREATE TABLE IF NOT EXISTS public.deliveries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE RESTRICT,
    resident_name TEXT,
    delivery_type TEXT NOT NULL DEFAULT 'courier'
        CHECK (delivery_type IN ('food', 'grocery', 'courier', 'medicine', 'other')),
    vendor_or_carrier TEXT NOT NULL,
    courier_name TEXT NOT NULL,
    courier_mobile TEXT,
    tracking_reference TEXT,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'at_gate'
        CHECK (status IN ('at_gate', 'notified', 'collected', 'returned')),
    recorded_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    collected_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_deliveries_apartment_id ON public.deliveries(apartment_id);
CREATE INDEX IF NOT EXISTS idx_deliveries_received_at ON public.deliveries(received_at DESC);

CREATE TABLE IF NOT EXISTS public.security_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL CHECK (char_length(trim(title)) >= 3),
    description TEXT NOT NULL CHECK (char_length(trim(description)) >= 5),
    alert_type TEXT NOT NULL DEFAULT 'suspicious_activity'
        CHECK (alert_type IN ('suspicious_activity', 'emergency', 'unauthorized_entry', 'fire_safety', 'other')),
    severity TEXT NOT NULL DEFAULT 'high'
        CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    location TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'acknowledged', 'resolved')),
    reported_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    resolved_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_security_alerts_created_at
    ON public.security_alerts(created_at DESC);

-- ============================================================================
-- 5. FACILITY BOOKING PORTAL
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.facilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'clubhouse',
    description TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT 'Community Amenity Wing',
    image_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    capacity INT NOT NULL CHECK (capacity > 0),
    opening_hours JSONB NOT NULL DEFAULT '{"open": "06:00", "close": "22:00"}'::jsonb,
    booking_duration_minutes INT NOT NULL DEFAULT 60 CHECK (booking_duration_minutes > 0),
    booking_charge NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    booking_rules TEXT NOT NULL DEFAULT 'Please vacate the facility on time and leave the space clean.',
    requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
    max_advance_days INT NOT NULL DEFAULT 30,
    min_cancel_hours INT NOT NULL DEFAULT 2,
    blocked_dates JSONB NOT NULL DEFAULT '[]'::jsonb,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

ALTER TABLE public.facilities
    ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'clubhouse',
    ADD COLUMN IF NOT EXISTS location TEXT NOT NULL DEFAULT 'Community Amenity Wing',
    ADD COLUMN IF NOT EXISTS image_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS booking_charge NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    ADD COLUMN IF NOT EXISTS booking_rules TEXT NOT NULL DEFAULT 'Please vacate the facility on time and leave the space clean.',
    ADD COLUMN IF NOT EXISTS requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS max_advance_days INT NOT NULL DEFAULT 30,
    ADD COLUMN IF NOT EXISTS min_cancel_hours INT NOT NULL DEFAULT 2,
    ADD COLUMN IF NOT EXISTS blocked_dates JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE TABLE IF NOT EXISTS public.bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    facility_id UUID NOT NULL REFERENCES public.facilities(id) ON DELETE RESTRICT,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    participants_count INT NOT NULL DEFAULT 1 CHECK (participants_count > 0),
    purpose TEXT,
    booking_reference TEXT,
    approval_note TEXT,
    reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    reminder_sent_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'confirmed',
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT chk_booking_time_order CHECK (end_at > start_at)
);

ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS participants_count INT NOT NULL DEFAULT 1 CHECK (participants_count > 0),
    ADD COLUMN IF NOT EXISTS booking_reference TEXT,
    ADD COLUMN IF NOT EXISTS approval_note TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS reminder_sent_at TIMESTAMPTZ;

UPDATE public.bookings
SET booking_reference = 'BKG-' || upper(substr(replace(id::text, '-', ''), 1, 6))
WHERE booking_reference IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_bookings_booking_reference
    ON public.bookings(booking_reference)
    WHERE booking_reference IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_bookings_facility_time ON public.bookings(facility_id, start_at);
CREATE INDEX IF NOT EXISTS idx_bookings_resident_id ON public.bookings(resident_id);

ALTER TABLE public.bookings DROP CONSTRAINT IF EXISTS bookings_status_check;
ALTER TABLE public.bookings
    ADD CONSTRAINT bookings_status_check
    CHECK (status IN ('pending_approval', 'confirmed', 'rejected', 'cancelled', 'completed'));

ALTER TABLE public.bookings DROP CONSTRAINT IF EXISTS excl_bookings_no_overlap;
ALTER TABLE public.bookings
    ADD CONSTRAINT excl_bookings_no_overlap EXCLUDE USING gist (
        facility_id WITH =,
        tstzrange(start_at, end_at, '[)') WITH &&
    ) WHERE (status IN ('confirmed', 'pending_approval'));

DROP TRIGGER IF EXISTS trg_bookings_updated_at ON public.bookings;
CREATE TRIGGER trg_bookings_updated_at
    BEFORE UPDATE ON public.bookings
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ============================================================================
-- 6. GROCERY MARKETPLACE, DEMAND AGGREGATION & AI GROUP PURCHASING
-- ============================================================================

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
    price_snapshot_hash TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

ALTER TABLE public.group_orders
    ADD COLUMN IF NOT EXISTS price_snapshot_hash TEXT;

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

CREATE TABLE IF NOT EXISTS public.grocery_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.grocery_products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID NOT NULL REFERENCES public.grocery_categories(id) ON DELETE RESTRICT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    bulk_price NUMERIC(10, 2) NOT NULL CHECK (bulk_price >= 0),
    min_bulk_quantity NUMERIC(10, 2) NOT NULL DEFAULT 10 CHECK (min_bulk_quantity > 0),
    image_url TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_grocery_products_category_id
    ON public.grocery_products(category_id);

DROP TRIGGER IF EXISTS trg_grocery_products_updated_at ON public.grocery_products;
CREATE TRIGGER trg_grocery_products_updated_at
    BEFORE UPDATE ON public.grocery_products
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.inventory (
    product_id UUID PRIMARY KEY REFERENCES public.grocery_products(id) ON DELETE CASCADE,
    stock_quantity NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    reserved_quantity NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (reserved_quantity >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.shopping_carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.grocery_products(id) ON DELETE CASCADE,
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_shopping_cart_resident_product UNIQUE (resident_id, product_id)
);

CREATE INDEX IF NOT EXISTS idx_shopping_carts_resident_id
    ON public.shopping_carts(resident_id);

CREATE TABLE IF NOT EXISTS public.grocery_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_reference TEXT NOT NULL UNIQUE,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE RESTRICT,
    fulfillment_type TEXT NOT NULL DEFAULT 'delivery'
        CHECK (fulfillment_type IN ('delivery', 'collection')),
    subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
    delivery_charge NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (delivery_charge >= 0),
    total_price NUMERIC(10, 2) NOT NULL CHECK (total_price >= 0),
    status TEXT NOT NULL DEFAULT 'order_placed'
        CHECK (status IN (
            'order_placed', 'confirmed', 'processing',
            'ready_for_delivery', 'delivered', 'cancelled'
        )),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_grocery_orders_resident_id
    ON public.grocery_orders(resident_id, created_at DESC);

DROP TRIGGER IF EXISTS trg_grocery_orders_updated_at ON public.grocery_orders;
CREATE TRIGGER trg_grocery_orders_updated_at
    BEFORE UPDATE ON public.grocery_orders
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.grocery_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.grocery_orders(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.grocery_products(id) ON DELETE RESTRICT,
    product_name TEXT NOT NULL,
    unit TEXT NOT NULL,
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(10, 2) NOT NULL CHECK (line_total >= 0)
);

CREATE INDEX IF NOT EXISTS idx_grocery_order_items_order_id
    ON public.grocery_order_items(order_id);

CREATE TABLE IF NOT EXISTS public.group_purchase_campaigns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_reference TEXT NOT NULL UNIQUE,
    product_id UUID NOT NULL REFERENCES public.grocery_products(id) ON DELETE RESTRICT,
    title TEXT NOT NULL,
    target_quantity NUMERIC(10, 2) NOT NULL CHECK (target_quantity > 0),
    current_quantity NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (current_quantity >= 0),
    unit TEXT NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    bulk_unit_price NUMERIC(10, 2) NOT NULL CHECK (bulk_unit_price >= 0),
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN (
            'open', 'target_reached', 'admin_approved',
            'ordered', 'delivered', 'cancelled'
        )),
    recommended_by_ai BOOLEAN NOT NULL DEFAULT FALSE,
    ai_rationale TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    approved_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_group_campaigns_status
    ON public.group_purchase_campaigns(status, created_at DESC);

DROP TRIGGER IF EXISTS trg_group_campaigns_updated_at ON public.group_purchase_campaigns;
CREATE TRIGGER trg_group_campaigns_updated_at
    BEFORE UPDATE ON public.group_purchase_campaigns
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.group_purchase_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id UUID NOT NULL REFERENCES public.group_purchase_campaigns(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES public.grocery_products(id) ON DELETE RESTRICT,
    product_name TEXT NOT NULL,
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    bulk_unit_price NUMERIC(10, 2) NOT NULL CHECK (bulk_unit_price >= 0)
);

CREATE TABLE IF NOT EXISTS public.group_purchase_participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id UUID NOT NULL REFERENCES public.group_purchase_campaigns(id) ON DELETE CASCADE,
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    quantity NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    estimated_cost NUMERIC(10, 2) NOT NULL CHECK (estimated_cost >= 0),
    approval_status TEXT NOT NULL DEFAULT 'approved'
        CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_group_campaign_participant UNIQUE (campaign_id, resident_id)
);

CREATE INDEX IF NOT EXISTS idx_group_campaign_participants_resident
    ON public.group_purchase_participants(resident_id);

-- ============================================================================
-- 7. NOTIFICATIONS, AI AGENT LOGS, AUDIT LOGS & IDEMPOTENCY
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recipient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    channel TEXT NOT NULL DEFAULT 'in_app'
        CHECK (channel IN ('in_app', 'email_sink', 'email', 'push', 'realtime')),
    event_type TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    priority TEXT NOT NULL DEFAULT 'normal'
        CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    deep_link TEXT,
    dedupe_key TEXT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'sent'
        CHECK (delivery_status IN ('sent', 'simulated_sink', 'failed')),
    safe_error_details TEXT,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    read_at TIMESTAMPTZ
);

ALTER TABLE public.notifications
    ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'general',
    ADD COLUMN IF NOT EXISTS priority TEXT NOT NULL DEFAULT 'normal'
        CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    ADD COLUMN IF NOT EXISTS deep_link TEXT,
    ADD COLUMN IF NOT EXISTS dedupe_key TEXT;

ALTER TABLE public.notifications DROP CONSTRAINT IF EXISTS notifications_channel_check;
ALTER TABLE public.notifications
    ADD CONSTRAINT notifications_channel_check
    CHECK (channel IN ('in_app', 'email_sink', 'email', 'push', 'realtime'));

CREATE INDEX IF NOT EXISTS idx_notifications_recipient_sent
    ON public.notifications(recipient_id, sent_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_notifications_recipient_dedupe
    ON public.notifications(recipient_id, dedupe_key)
    WHERE dedupe_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.notification_preferences (
    user_id UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
    in_app_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    realtime_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    email_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    push_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    quiet_hours_start TEXT,
    quiet_hours_end TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

DROP TRIGGER IF EXISTS trg_notification_preferences_updated_at ON public.notification_preferences;
CREATE TRIGGER trg_notification_preferences_updated_at
    BEFORE UPDATE ON public.notification_preferences
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.agent_execution_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id UUID NOT NULL,
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    agent TEXT NOT NULL,
    tool TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('running', 'completed', 'pending_approval', 'failed', 'blocked')),
    input_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    safe_result_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_code TEXT,
    idempotency_key TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_agent_exec_execution_id
    ON public.agent_execution_logs(execution_id, started_at);
CREATE INDEX IF NOT EXISTS idx_agent_exec_actor_id
    ON public.agent_execution_logs(actor_id, started_at DESC);

-- ============================================================================
-- 8. MULTI-AGENT REGISTRY, WORKFLOW ENGINE & HUMAN APPROVAL REQUESTS
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.ai_agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_key TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    domain TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    responsibilities JSONB NOT NULL DEFAULT '[]'::jsonb,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

DROP TRIGGER IF EXISTS trg_ai_agents_updated_at ON public.ai_agents;
CREATE TRIGGER trg_ai_agents_updated_at
    BEFORE UPDATE ON public.ai_agents
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE IF NOT EXISTS public.agent_executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id UUID NOT NULL UNIQUE,
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    actor_role TEXT NOT NULL,
    domain TEXT NOT NULL,
    specialist_agent TEXT NOT NULL,
    intent TEXT NOT NULL,
    trigger_event TEXT,
    llm_mode TEXT NOT NULL DEFAULT 'deterministic_fallback',
    approval_state TEXT NOT NULL DEFAULT 'not_required',
    status TEXT NOT NULL
        CHECK (status IN ('running', 'completed', 'pending_approval', 'failed', 'blocked')),
    summary TEXT NOT NULL DEFAULT '',
    duration_ms INT NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_agent_executions_actor
    ON public.agent_executions(actor_id, started_at DESC);

CREATE TABLE IF NOT EXISTS public.workflow_definitions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    trigger_event TEXT NOT NULL,
    agent_key TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    steps_config JSONB NOT NULL DEFAULT '[]'::jsonb,
    max_retries INT NOT NULL DEFAULT 2 CHECK (max_retries >= 0 AND max_retries <= 5),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.workflow_executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID REFERENCES public.workflow_definitions(id) ON DELETE SET NULL,
    workflow_key TEXT NOT NULL,
    trigger_event TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    idempotency_key TEXT,
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'waiting_approval', 'completed', 'failed', 'cancelled')),
    retry_count INT NOT NULL DEFAULT 0,
    max_retries INT NOT NULL DEFAULT 2,
    error_message TEXT,
    context JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    finished_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_workflow_executions_idempotency
    ON public.workflow_executions(idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_workflow_executions_status
    ON public.workflow_executions(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_workflow_executions_actor
    ON public.workflow_executions(actor_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.workflow_execution_steps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_execution_id UUID NOT NULL REFERENCES public.workflow_executions(id) ON DELETE CASCADE,
    step_order INT NOT NULL,
    step_name TEXT NOT NULL,
    action_type TEXT NOT NULL,
    agent_key TEXT,
    tool_name TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'running', 'completed', 'waiting_approval', 'failed', 'skipped')),
    input_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    output_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    duration_ms INT NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_workflow_steps_exec_id
    ON public.workflow_execution_steps(workflow_execution_id, step_order);

CREATE TABLE IF NOT EXISTS public.approval_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_execution_id UUID REFERENCES public.workflow_executions(id) ON DELETE SET NULL,
    request_type TEXT NOT NULL
        CHECK (request_type IN (
            'supplier_bulk_purchase', 'emergency_escalation',
            'workflow_action', 'visitor_host_approval'
        )),
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    requested_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    assigned_role TEXT NOT NULL DEFAULT 'admin'
        CHECK (assigned_role IN ('admin', 'resident', 'security')),
    target_user_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
    decision_note TEXT,
    decided_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    decided_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_approval_requests_status
    ON public.approval_requests(status, created_at DESC);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp
    ON public.audit_logs(timestamp DESC);

CREATE TABLE IF NOT EXISTS public.idempotency_records (
    idempotency_key TEXT PRIMARY KEY,
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    result_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);
