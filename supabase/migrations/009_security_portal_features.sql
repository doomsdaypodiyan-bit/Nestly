-- Nestly Security Management Portal Migration (Visitor Extensions, Deliveries, Security Alerts)

-- 1. Extend visitors table with category, contact, vehicle, photo, entry reference & gate timestamps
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

CREATE INDEX IF NOT EXISTS idx_visitors_category ON public.visitors(visitor_category);

-- 2. Delivery Management Table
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

-- 3. Security Alerts & Incident History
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
