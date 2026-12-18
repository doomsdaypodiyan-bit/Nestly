-- Nestly Week 2 Row-Level Security (RLS) Policies
-- Enforces role-scoped access across Work Orders, Visitors, Grocery/Procurement, and Facility Bookings.

ALTER TABLE public.work_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitor_approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitor_entry_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vendors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vendor_quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.facilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bookings ENABLE ROW LEVEL SECURITY;

-- Helper: returns technician row ID for the authenticated user (if any)
CREATE OR REPLACE FUNCTION public.current_technician_id()
RETURNS UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT id FROM public.technicians WHERE profile_id = auth.uid() LIMIT 1;
$$;

-- 1. Work Orders
DROP POLICY IF EXISTS "work_orders_select_role_scoped" ON public.work_orders;
CREATE POLICY "work_orders_select_role_scoped"
    ON public.work_orders FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR technician_id = public.current_technician_id()
        OR EXISTS (
            SELECT 1 FROM public.complaints c
            WHERE c.id = work_orders.complaint_id AND c.resident_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "work_orders_admin_insert" ON public.work_orders;
CREATE POLICY "work_orders_admin_insert"
    ON public.work_orders FOR INSERT
    TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "work_orders_admin_or_assigned_tech_update" ON public.work_orders;
CREATE POLICY "work_orders_admin_or_assigned_tech_update"
    ON public.work_orders FOR UPDATE
    TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR technician_id = public.current_technician_id()
    )
    WITH CHECK (
        public.current_user_role() = 'admin'
        OR technician_id = public.current_technician_id()
    );

-- 2. Visitors, Approvals, Entry Logs
DROP POLICY IF EXISTS "visitors_select_role_scoped" ON public.visitors;
CREATE POLICY "visitors_select_role_scoped"
    ON public.visitors FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(host_apartment_id)
    );

DROP POLICY IF EXISTS "visitors_insert_security_or_resident" ON public.visitors;
CREATE POLICY "visitors_insert_security_or_resident"
    ON public.visitors FOR INSERT
    TO authenticated
    WITH CHECK (
        created_by = auth.uid()
        AND (
            public.current_user_role() IN ('admin', 'security')
            OR (
                public.current_user_role() = 'resident'
                AND public.is_active_resident_of(host_apartment_id)
            )
        )
    );

DROP POLICY IF EXISTS "visitors_update_staff_or_host" ON public.visitors;
CREATE POLICY "visitors_update_staff_or_host"
    ON public.visitors FOR UPDATE
    TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(host_apartment_id)
    );

DROP POLICY IF EXISTS "visitor_approvals_select_scoped" ON public.visitor_approvals;
CREATE POLICY "visitor_approvals_select_scoped"
    ON public.visitor_approvals FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR EXISTS (
            SELECT 1 FROM public.visitors v
            WHERE v.id = visitor_approvals.visitor_id
              AND public.is_active_resident_of(v.host_apartment_id)
        )
    );

DROP POLICY IF EXISTS "visitor_approvals_insert_host_resident" ON public.visitor_approvals;
CREATE POLICY "visitor_approvals_insert_host_resident"
    ON public.visitor_approvals FOR INSERT
    TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
        AND EXISTS (
            SELECT 1 FROM public.visitors v
            WHERE v.id = visitor_approvals.visitor_id
              AND public.is_active_resident_of(v.host_apartment_id)
        )
    );

DROP POLICY IF EXISTS "visitor_entry_logs_select_staff_or_host" ON public.visitor_entry_logs;
CREATE POLICY "visitor_entry_logs_select_staff_or_host"
    ON public.visitor_entry_logs FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR EXISTS (
            SELECT 1 FROM public.visitors v
            WHERE v.id = visitor_entry_logs.visitor_id
              AND public.is_active_resident_of(v.host_apartment_id)
        )
    );

DROP POLICY IF EXISTS "visitor_entry_logs_insert_security_only" ON public.visitor_entry_logs;
CREATE POLICY "visitor_entry_logs_insert_security_only"
    ON public.visitor_entry_logs FOR INSERT
    TO authenticated
    WITH CHECK (
        guard_profile_id = auth.uid()
        AND public.current_user_role() = 'security'
    );

-- 3. Grocery & Group Procurement
DROP POLICY IF EXISTS "grocery_requests_select_own_or_admin" ON public.grocery_requests;
CREATE POLICY "grocery_requests_select_own_or_admin"
    ON public.grocery_requests FOR SELECT
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "grocery_requests_insert_resident" ON public.grocery_requests;
CREATE POLICY "grocery_requests_insert_resident"
    ON public.grocery_requests FOR INSERT
    TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
        AND public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "vendors_select_authenticated" ON public.vendors;
CREATE POLICY "vendors_select_authenticated"
    ON public.vendors FOR SELECT
    TO authenticated
    USING (active = TRUE OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "vendor_quotes_select_authenticated" ON public.vendor_quotes;
CREATE POLICY "vendor_quotes_select_authenticated"
    ON public.vendor_quotes FOR SELECT
    TO authenticated
    USING (TRUE);

DROP POLICY IF EXISTS "group_orders_select_participant_or_admin" ON public.group_orders;
CREATE POLICY "group_orders_select_participant_or_admin"
    ON public.group_orders FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR EXISTS (
            SELECT 1 FROM public.order_participants op
            WHERE op.group_order_id = group_orders.id AND op.resident_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "group_order_items_select_participant_or_admin" ON public.group_order_items;
CREATE POLICY "group_order_items_select_participant_or_admin"
    ON public.group_order_items FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR EXISTS (
            SELECT 1 FROM public.order_participants op
            WHERE op.group_order_id = group_order_items.group_order_id
              AND op.resident_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "order_participants_select_own_or_admin" ON public.order_participants;
CREATE POLICY "order_participants_select_own_or_admin"
    ON public.order_participants FOR SELECT
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "order_participants_update_own_decision" ON public.order_participants;
CREATE POLICY "order_participants_update_own_decision"
    ON public.order_participants FOR UPDATE
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (resident_id = auth.uid() OR public.current_user_role() = 'admin');

-- 4. Facilities & Bookings
DROP POLICY IF EXISTS "facilities_select_authenticated" ON public.facilities;
CREATE POLICY "facilities_select_authenticated"
    ON public.facilities FOR SELECT
    TO authenticated
    USING (active = TRUE OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "bookings_select_authenticated" ON public.bookings;
CREATE POLICY "bookings_select_authenticated"
    ON public.bookings FOR SELECT
    TO authenticated
    USING (
        resident_id = auth.uid()
        OR public.current_user_role() = 'admin'
        OR status = 'confirmed'
    );

DROP POLICY IF EXISTS "bookings_insert_resident" ON public.bookings;
CREATE POLICY "bookings_insert_resident"
    ON public.bookings FOR INSERT
    TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
    );

DROP POLICY IF EXISTS "bookings_update_own_or_admin" ON public.bookings;
CREATE POLICY "bookings_update_own_or_admin"
    ON public.bookings FOR UPDATE
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (resident_id = auth.uid() OR public.current_user_role() = 'admin');
