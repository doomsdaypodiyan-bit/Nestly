-- Nestly Facility Booking Management Extensions (Details, Charges, Rules, Blocked Dates, Approval Workflow)

-- 1. Extend facilities table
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

-- 2. Extend bookings table & status check
ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS participants_count INT NOT NULL DEFAULT 1 CHECK (participants_count > 0),
    ADD COLUMN IF NOT EXISTS booking_reference TEXT,
    ADD COLUMN IF NOT EXISTS approval_note TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

UPDATE public.bookings
SET booking_reference = 'BKG-' || upper(substr(replace(id::text, '-', ''), 1, 6))
WHERE booking_reference IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_bookings_booking_reference
    ON public.bookings(booking_reference)
    WHERE booking_reference IS NOT NULL;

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

-- 3. Allow admins to manage facilities & review bookings under RLS
DROP POLICY IF EXISTS "facilities_manage_admin" ON public.facilities;
CREATE POLICY "facilities_manage_admin"
    ON public.facilities FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');
