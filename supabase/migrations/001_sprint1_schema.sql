-- Nestly Sprint 1 Schema Migration
-- Creates core identity, apartment, technician, and complaint tables.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Profiles: links Supabase auth.users to authoritative application roles
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'resident'
        CHECK (role IN ('resident', 'admin', 'security', 'technician')),
    display_name TEXT NOT NULL,
    phone TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_profiles_role ON public.profiles(role);

-- 2. Apartments
CREATE TABLE IF NOT EXISTS public.apartments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    block TEXT NOT NULL,
    unit_number TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'occupied'
        CHECK (status IN ('occupied', 'vacant', 'maintenance')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_apartments_block_unit UNIQUE (block, unit_number)
);

-- 3. Resident <-> Apartment household membership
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

-- 4. Technicians (Sprint 1 placeholder for Week 4 maintenance assignment)
CREATE TABLE IF NOT EXISTS public.technicians (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    skills TEXT[] NOT NULL DEFAULT '{}',
    availability_status TEXT NOT NULL DEFAULT 'available'
        CHECK (availability_status IN ('available', 'busy', 'offline')),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- 5. Complaints
CREATE TABLE IF NOT EXISTS public.complaints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resident_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    apartment_id UUID NOT NULL REFERENCES public.apartments(id) ON DELETE RESTRICT,
    category TEXT NOT NULL
        CHECK (category IN (
            'plumbing',
            'electrical',
            'hvac',
            'cleaning',
            'security',
            'elevator',
            'common_area',
            'other'
        )),
    description TEXT NOT NULL CHECK (char_length(trim(description)) >= 10),
    priority TEXT NOT NULL DEFAULT 'medium'
        CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    ai_suggested_priority TEXT
        CHECK (ai_suggested_priority IS NULL OR ai_suggested_priority IN ('low', 'medium', 'high', 'urgent')),
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN (
            'submitted',
            'triaged',
            'assigned',
            'in_progress',
            'resolved',
            'closed',
            'rejected'
        )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_complaints_resident_id ON public.complaints(resident_id);
CREATE INDEX IF NOT EXISTS idx_complaints_apartment_id ON public.complaints(apartment_id);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON public.complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_created_at ON public.complaints(created_at DESC);

-- Automatic updated_at trigger
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = timezone('utc', now());
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_complaints_updated_at ON public.complaints;
CREATE TRIGGER trg_complaints_updated_at
    BEFORE UPDATE ON public.complaints
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- Automatic profile provisioning on auth.users creation.
-- Always assigns 'resident' role regardless of client metadata.
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, role, display_name)
    VALUES (
        NEW.id,
        'resident',
        COALESCE(
            NULLIF(trim(NEW.raw_user_meta_data ->> 'display_name'), ''),
            split_part(COALESCE(NEW.email, 'resident'), '@', 1)
        )
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_user();
