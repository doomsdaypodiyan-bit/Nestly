-- =====================================================================
-- Resident Management Portal Extensions (007 + 008)
-- =====================================================================

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS avatar_url TEXT;

ALTER TABLE public.apartments
    ADD COLUMN IF NOT EXISTS floor_number INTEGER;

UPDATE public.apartments
SET floor_number = GREATEST(1, COALESCE(NULLIF(regexp_replace(unit_number, '[^0-9]', '', 'g'), '')::INTEGER / 100, 1))
WHERE floor_number IS NULL;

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

ALTER TABLE public.complaints
    ADD COLUMN IF NOT EXISTS image_urls JSONB NOT NULL DEFAULT '[]'::jsonb;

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

ALTER TABLE public.family_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_notices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_contacts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "family_members_select_own_or_admin" ON public.family_members;
CREATE POLICY "family_members_select_own_or_admin"
    ON public.family_members FOR SELECT
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "family_members_insert_own" ON public.family_members;
CREATE POLICY "family_members_insert_own"
    ON public.family_members FOR INSERT
    TO authenticated
    WITH CHECK (resident_id = auth.uid());

DROP POLICY IF EXISTS "family_members_delete_own_or_admin" ON public.family_members;
CREATE POLICY "family_members_delete_own_or_admin"
    ON public.family_members FOR DELETE
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "community_notices_select_authenticated" ON public.community_notices;
CREATE POLICY "community_notices_select_authenticated"
    ON public.community_notices FOR SELECT
    TO authenticated
    USING (TRUE);

DROP POLICY IF EXISTS "community_notices_insert_admin" ON public.community_notices;
CREATE POLICY "community_notices_insert_admin"
    ON public.community_notices FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "community_events_select_authenticated" ON public.community_events;
CREATE POLICY "community_events_select_authenticated"
    ON public.community_events FOR SELECT
    TO authenticated
    USING (TRUE);

DROP POLICY IF EXISTS "community_events_insert_admin" ON public.community_events;
CREATE POLICY "community_events_insert_admin"
    ON public.community_events FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "community_contacts_select_authenticated" ON public.community_contacts;
CREATE POLICY "community_contacts_select_authenticated"
    ON public.community_contacts FOR SELECT
    TO authenticated
    USING (TRUE);

DROP POLICY IF EXISTS "community_contacts_insert_admin" ON public.community_contacts;
CREATE POLICY "community_contacts_insert_admin"
    ON public.community_contacts FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

-- =====================================================================
-- Security Management Portal Extensions (009 + 010)
-- =====================================================================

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

ALTER TABLE public.deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.security_alerts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "deliveries_select_own_or_staff" ON public.deliveries;
CREATE POLICY "deliveries_select_own_or_staff"
    ON public.deliveries FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() IN ('security', 'admin')
        OR public.is_active_resident(apartment_id)
    );

DROP POLICY IF EXISTS "deliveries_insert_staff" ON public.deliveries;
CREATE POLICY "deliveries_insert_staff"
    ON public.deliveries FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "deliveries_update_own_or_staff" ON public.deliveries;
CREATE POLICY "deliveries_update_own_or_staff"
    ON public.deliveries FOR UPDATE
    TO authenticated
    USING (
        public.current_user_role() IN ('security', 'admin')
        OR public.is_active_resident(apartment_id)
    );

DROP POLICY IF EXISTS "security_alerts_select_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_select_staff"
    ON public.security_alerts FOR SELECT
    TO authenticated
    USING (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "security_alerts_insert_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_insert_staff"
    ON public.security_alerts FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "security_alerts_update_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_update_staff"
    ON public.security_alerts FOR UPDATE
    TO authenticated
    USING (public.current_user_role() IN ('security', 'admin'));

-- =====================================================================
-- Facility Booking Management Extensions (011)
-- =====================================================================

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

DROP POLICY IF EXISTS "facilities_manage_admin" ON public.facilities;
CREATE POLICY "facilities_manage_admin"
    ON public.facilities FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

-- =====================================================================
-- AI-Powered Grocery Marketplace & Group Purchasing (012 + 013)
-- =====================================================================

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
            'order_placed',
            'confirmed',
            'processing',
            'ready_for_delivery',
            'delivered',
            'cancelled'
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
            'open',
            'target_reached',
            'admin_approved',
            'ordered',
            'delivered',
            'cancelled'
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

ALTER TABLE public.grocery_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopping_carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_campaigns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_participants ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "grocery_categories_select_auth" ON public.grocery_categories;
CREATE POLICY "grocery_categories_select_auth"
    ON public.grocery_categories FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS "grocery_categories_admin_all" ON public.grocery_categories;
CREATE POLICY "grocery_categories_admin_all"
    ON public.grocery_categories FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "grocery_products_select_auth" ON public.grocery_products;
CREATE POLICY "grocery_products_select_auth"
    ON public.grocery_products FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS "grocery_products_admin_all" ON public.grocery_products;
CREATE POLICY "grocery_products_admin_all"
    ON public.grocery_products FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "inventory_select_auth" ON public.inventory;
CREATE POLICY "inventory_select_auth"
    ON public.inventory FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS "inventory_admin_all" ON public.inventory;
CREATE POLICY "inventory_admin_all"
    ON public.inventory FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "shopping_carts_own_all" ON public.shopping_carts;
CREATE POLICY "shopping_carts_own_all"
    ON public.shopping_carts FOR ALL TO authenticated
    USING (resident_id = auth.uid())
    WITH CHECK (resident_id = auth.uid());

DROP POLICY IF EXISTS "grocery_orders_select_own_or_admin" ON public.grocery_orders;
CREATE POLICY "grocery_orders_select_own_or_admin"
    ON public.grocery_orders FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');
DROP POLICY IF EXISTS "grocery_orders_insert_own" ON public.grocery_orders;
CREATE POLICY "grocery_orders_insert_own"
    ON public.grocery_orders FOR INSERT TO authenticated
    WITH CHECK (resident_id = auth.uid());
DROP POLICY IF EXISTS "grocery_orders_update_own_or_admin" ON public.grocery_orders;
CREATE POLICY "grocery_orders_update_own_or_admin"
    ON public.grocery_orders FOR UPDATE TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "grocery_order_items_select_own_or_admin" ON public.grocery_order_items;
CREATE POLICY "grocery_order_items_select_own_or_admin"
    ON public.grocery_order_items FOR SELECT TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR EXISTS (
            SELECT 1 FROM public.grocery_orders o
            WHERE o.id = order_id AND o.resident_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "group_campaigns_select_auth" ON public.group_purchase_campaigns;
CREATE POLICY "group_campaigns_select_auth"
    ON public.group_purchase_campaigns FOR SELECT TO authenticated USING (TRUE);
DROP POLICY IF EXISTS "group_campaigns_admin_all" ON public.group_purchase_campaigns;
CREATE POLICY "group_campaigns_admin_all"
    ON public.group_purchase_campaigns FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "group_campaign_items_select_auth" ON public.group_purchase_items;
CREATE POLICY "group_campaign_items_select_auth"
    ON public.group_purchase_items FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "group_campaign_participants_select_own_or_admin" ON public.group_purchase_participants;
CREATE POLICY "group_campaign_participants_select_own_or_admin"
    ON public.group_purchase_participants FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');
DROP POLICY IF EXISTS "group_campaign_participants_insert_own" ON public.group_purchase_participants;
CREATE POLICY "group_campaign_participants_insert_own"
    ON public.group_purchase_participants FOR INSERT TO authenticated
    WITH CHECK (resident_id = auth.uid());

NOTIFY pgrst, 'reload schema';
