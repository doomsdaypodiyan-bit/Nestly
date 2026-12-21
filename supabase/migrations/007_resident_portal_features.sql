-- Nestly Resident Portal Features Migration (Profile Photo, Apartment Floor, Family Members, Complaint Attachments, Community Info)

-- 1. Profile photo URL
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS avatar_url TEXT;

-- 2. Apartment floor number
ALTER TABLE public.apartments
    ADD COLUMN IF NOT EXISTS floor_number INTEGER;

-- Populate sensible default floor numbers for existing 3-digit units if null
UPDATE public.apartments
SET floor_number = GREATEST(1, COALESCE(NULLIF(regexp_replace(unit_number, '[^0-9]', '', 'g'), '')::INTEGER / 100, 1))
WHERE floor_number IS NULL;

-- 3. Family Members linked to resident profile & optional apartment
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

-- 4. Complaint image attachments
ALTER TABLE public.complaints
    ADD COLUMN IF NOT EXISTS image_urls JSONB NOT NULL DEFAULT '[]'::jsonb;

-- 5. Community Notices & Announcements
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

-- 6. Community Events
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

-- 7. Important Community Contacts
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
