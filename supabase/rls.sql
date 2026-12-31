-- ============================================================================
-- Nestly — Complete Row-Level Security (RLS) Policies & Security Helpers
-- Covers all Nestly tables for Resident, Security, Maintenance & Admin roles.
-- ============================================================================

-- Helper functions (SECURITY DEFINER avoids recursive RLS evaluation)
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT role FROM public.profiles
    WHERE id = (select auth.uid())
      AND status = 'active';
$$;

CREATE OR REPLACE FUNCTION public.current_user_status()
RETURNS TEXT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT status FROM public.profiles WHERE id = (select auth.uid());
$$;

CREATE OR REPLACE FUNCTION public.is_active_resident_of(target_apartment_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.resident_apartments ra
        JOIN public.profiles p ON p.id = ra.resident_id
        WHERE ra.resident_id = (select auth.uid())
          AND ra.apartment_id = target_apartment_id
          AND p.status = 'active'
          AND p.role = 'resident'
          AND ra.active_from <= timezone('utc', now())
          AND (ra.active_to IS NULL OR ra.active_to > timezone('utc', now()))
    );
$$;

CREATE OR REPLACE FUNCTION public.current_technician_id()
RETURNS UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT t.id
    FROM public.technicians t
    JOIN public.profiles p ON p.id = t.profile_id
    WHERE t.profile_id = (select auth.uid())
      AND p.status = 'active'
      AND p.role = 'maintenance'
      AND t.active = TRUE
    LIMIT 1;
$$;

-- Prevent non-admin users from escalating role, status, or review metadata
CREATE OR REPLACE FUNCTION public.prevent_role_escalation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF auth.uid() IS NOT NULL AND public.current_user_role() <> 'admin' THEN
        IF NEW.role IS DISTINCT FROM OLD.role
           OR NEW.status IS DISTINCT FROM OLD.status
           OR NEW.email_verified IS DISTINCT FROM OLD.email_verified
           OR NEW.invited_by IS DISTINCT FROM OLD.invited_by
           OR NEW.invited_role IS DISTINCT FROM OLD.invited_role
           OR NEW.status_reason IS DISTINCT FROM OLD.status_reason
           OR NEW.reviewed_by IS DISTINCT FROM OLD.reviewed_by
           OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at THEN
            RAISE EXCEPTION 'Only administrators can change user roles or account activation statuses';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_prevent_role_escalation ON public.profiles;
CREATE TRIGGER trg_profiles_prevent_role_escalation
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_role_escalation();

REVOKE ALL ON FUNCTION public.prevent_role_escalation() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.current_user_role() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_user_role() TO authenticated;
REVOKE ALL ON FUNCTION public.current_user_status() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_user_status() TO authenticated;
REVOKE ALL ON FUNCTION public.is_active_resident_of(UUID) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.is_active_resident_of(UUID) TO authenticated;
REVOKE ALL ON FUNCTION public.current_technician_id() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_technician_id() TO authenticated;

-- Enable RLS across all tables
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.apartments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resident_apartments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.family_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_notices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.technicians ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.complaints ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.work_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitor_approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visitor_entry_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.security_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.facilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vendors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vendor_quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopping_carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_campaigns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notification_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_execution_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_agents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_definitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_execution_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.approval_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.idempotency_records ENABLE ROW LEVEL SECURITY;

-- 1. Identity & Household
DROP POLICY IF EXISTS "profiles_select_own_or_admin" ON public.profiles;
CREATE POLICY "profiles_select_own_or_admin"
    ON public.profiles FOR SELECT TO authenticated
    USING (id = (select auth.uid()) OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "profiles_insert_own_resident" ON public.profiles;
CREATE POLICY "profiles_insert_own_resident"
    ON public.profiles FOR INSERT TO authenticated
    WITH CHECK (id = (select auth.uid()) AND role = 'resident' AND status = 'active');

DROP POLICY IF EXISTS "staff_invitations_admin_all" ON public.staff_invitations;
CREATE POLICY "staff_invitations_admin_all"
    ON public.staff_invitations FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "profiles_update_own_or_admin" ON public.profiles;
CREATE POLICY "profiles_update_own_or_admin"
    ON public.profiles FOR UPDATE TO authenticated
    USING (id = (select auth.uid()) OR public.current_user_role() = 'admin')
    WITH CHECK (id = (select auth.uid()) OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "apartments_select_member_or_staff" ON public.apartments;
CREATE POLICY "apartments_select_member_or_staff"
    ON public.apartments FOR SELECT TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(id)
    );

DROP POLICY IF EXISTS "apartments_admin_manage" ON public.apartments;
CREATE POLICY "apartments_admin_manage"
    ON public.apartments FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "resident_apartments_select_own_or_admin" ON public.resident_apartments;
CREATE POLICY "resident_apartments_select_own_or_admin"
    ON public.resident_apartments FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "resident_apartments_admin_manage" ON public.resident_apartments;
CREATE POLICY "resident_apartments_admin_manage"
    ON public.resident_apartments FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "family_members_select_own_or_admin" ON public.family_members;
CREATE POLICY "family_members_select_own_or_admin"
    ON public.family_members FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "family_members_insert_own" ON public.family_members;
CREATE POLICY "family_members_insert_own"
    ON public.family_members FOR INSERT TO authenticated
    WITH CHECK (resident_id = auth.uid());

DROP POLICY IF EXISTS "family_members_delete_own_or_admin" ON public.family_members;
CREATE POLICY "family_members_delete_own_or_admin"
    ON public.family_members FOR DELETE TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

-- 2. Community Information
DROP POLICY IF EXISTS "community_notices_select_authenticated" ON public.community_notices;
CREATE POLICY "community_notices_select_authenticated"
    ON public.community_notices FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "community_notices_insert_admin" ON public.community_notices;
CREATE POLICY "community_notices_insert_admin"
    ON public.community_notices FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "community_events_select_authenticated" ON public.community_events;
CREATE POLICY "community_events_select_authenticated"
    ON public.community_events FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "community_events_insert_admin" ON public.community_events;
CREATE POLICY "community_events_insert_admin"
    ON public.community_events FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "community_contacts_select_authenticated" ON public.community_contacts;
CREATE POLICY "community_contacts_select_authenticated"
    ON public.community_contacts FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "community_contacts_insert_admin" ON public.community_contacts;
CREATE POLICY "community_contacts_insert_admin"
    ON public.community_contacts FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

-- 3. Maintenance & Work Orders
DROP POLICY IF EXISTS "technicians_select_self_or_admin" ON public.technicians;
CREATE POLICY "technicians_select_self_or_admin"
    ON public.technicians FOR SELECT TO authenticated
    USING (profile_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "technicians_admin_manage" ON public.technicians;
CREATE POLICY "technicians_admin_manage"
    ON public.technicians FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "complaints_select_own_or_admin" ON public.complaints;
CREATE POLICY "complaints_select_own_or_admin"
    ON public.complaints FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "complaints_insert_own_active_apartment" ON public.complaints;
CREATE POLICY "complaints_insert_own_active_apartment"
    ON public.complaints FOR INSERT TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
        AND public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "complaints_update_admin_only" ON public.complaints;
CREATE POLICY "complaints_update_admin_only"
    ON public.complaints FOR UPDATE TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "work_orders_select_role_scoped" ON public.work_orders;
CREATE POLICY "work_orders_select_role_scoped"
    ON public.work_orders FOR SELECT TO authenticated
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
    ON public.work_orders FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "work_orders_admin_or_assigned_tech_update" ON public.work_orders;
CREATE POLICY "work_orders_admin_or_assigned_tech_update"
    ON public.work_orders FOR UPDATE TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR technician_id = public.current_technician_id()
    )
    WITH CHECK (
        public.current_user_role() = 'admin'
        OR technician_id = public.current_technician_id()
    );

-- 4. Security, Visitors & Deliveries
DROP POLICY IF EXISTS "visitors_select_role_scoped" ON public.visitors;
CREATE POLICY "visitors_select_role_scoped"
    ON public.visitors FOR SELECT TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(host_apartment_id)
    );

DROP POLICY IF EXISTS "visitors_insert_security_or_resident" ON public.visitors;
CREATE POLICY "visitors_insert_security_or_resident"
    ON public.visitors FOR INSERT TO authenticated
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
    ON public.visitors FOR UPDATE TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(host_apartment_id)
    );

DROP POLICY IF EXISTS "visitor_approvals_select_scoped" ON public.visitor_approvals;
CREATE POLICY "visitor_approvals_select_scoped"
    ON public.visitor_approvals FOR SELECT TO authenticated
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
    ON public.visitor_approvals FOR INSERT TO authenticated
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
    ON public.visitor_entry_logs FOR SELECT TO authenticated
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
    ON public.visitor_entry_logs FOR INSERT TO authenticated
    WITH CHECK (
        guard_profile_id = auth.uid()
        AND public.current_user_role() = 'security'
    );

DROP POLICY IF EXISTS "deliveries_select_own_or_staff" ON public.deliveries;
CREATE POLICY "deliveries_select_own_or_staff"
    ON public.deliveries FOR SELECT TO authenticated
    USING (
        public.current_user_role() IN ('security', 'admin')
        OR public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "deliveries_insert_staff" ON public.deliveries;
CREATE POLICY "deliveries_insert_staff"
    ON public.deliveries FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "deliveries_update_own_or_staff" ON public.deliveries;
CREATE POLICY "deliveries_update_own_or_staff"
    ON public.deliveries FOR UPDATE TO authenticated
    USING (
        public.current_user_role() IN ('security', 'admin')
        OR public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "security_alerts_select_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_select_staff"
    ON public.security_alerts FOR SELECT TO authenticated
    USING (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "security_alerts_insert_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_insert_staff"
    ON public.security_alerts FOR INSERT TO authenticated
    WITH CHECK (public.current_user_role() IN ('security', 'admin'));

DROP POLICY IF EXISTS "security_alerts_update_staff" ON public.security_alerts;
CREATE POLICY "security_alerts_update_staff"
    ON public.security_alerts FOR UPDATE TO authenticated
    USING (public.current_user_role() IN ('security', 'admin'));

-- 5. Facilities & Bookings
DROP POLICY IF EXISTS "facilities_select_authenticated" ON public.facilities;
CREATE POLICY "facilities_select_authenticated"
    ON public.facilities FOR SELECT TO authenticated
    USING (active = TRUE OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "facilities_manage_admin" ON public.facilities;
CREATE POLICY "facilities_manage_admin"
    ON public.facilities FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "bookings_select_authenticated" ON public.bookings;
CREATE POLICY "bookings_select_authenticated"
    ON public.bookings FOR SELECT TO authenticated
    USING (
        resident_id = auth.uid()
        OR public.current_user_role() = 'admin'
        OR status = 'confirmed'
    );

DROP POLICY IF EXISTS "bookings_insert_resident" ON public.bookings;
CREATE POLICY "bookings_insert_resident"
    ON public.bookings FOR INSERT TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
    );

DROP POLICY IF EXISTS "bookings_update_own_or_admin" ON public.bookings;
CREATE POLICY "bookings_update_own_or_admin"
    ON public.bookings FOR UPDATE TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (resident_id = auth.uid() OR public.current_user_role() = 'admin');

-- 6. Grocery Procurement & Marketplace
DROP POLICY IF EXISTS "grocery_requests_select_own_or_admin" ON public.grocery_requests;
CREATE POLICY "grocery_requests_select_own_or_admin"
    ON public.grocery_requests FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "grocery_requests_insert_resident" ON public.grocery_requests;
CREATE POLICY "grocery_requests_insert_resident"
    ON public.grocery_requests FOR INSERT TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
        AND public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "vendors_select_authenticated" ON public.vendors;
CREATE POLICY "vendors_select_authenticated"
    ON public.vendors FOR SELECT TO authenticated
    USING (active = TRUE OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "vendor_quotes_select_authenticated" ON public.vendor_quotes;
CREATE POLICY "vendor_quotes_select_authenticated"
    ON public.vendor_quotes FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "group_orders_select_participant_or_admin" ON public.group_orders;
CREATE POLICY "group_orders_select_participant_or_admin"
    ON public.group_orders FOR SELECT TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR EXISTS (
            SELECT 1 FROM public.order_participants op
            WHERE op.group_order_id = group_orders.id AND op.resident_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "group_order_items_select_participant_or_admin" ON public.group_order_items;
CREATE POLICY "group_order_items_select_participant_or_admin"
    ON public.group_order_items FOR SELECT TO authenticated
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
    ON public.order_participants FOR SELECT TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "order_participants_update_own_decision" ON public.order_participants;
CREATE POLICY "order_participants_update_own_decision"
    ON public.order_participants FOR UPDATE TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (resident_id = auth.uid() OR public.current_user_role() = 'admin');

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

-- 7. Notifications, AI Agent Execution Logs, Audit & Idempotency
DROP POLICY IF EXISTS "notifications_select_own_or_admin" ON public.notifications;
CREATE POLICY "notifications_select_own_or_admin"
    ON public.notifications FOR SELECT TO authenticated
    USING (recipient_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "notifications_update_own_read" ON public.notifications;
CREATE POLICY "notifications_update_own_read"
    ON public.notifications FOR UPDATE TO authenticated
    USING (recipient_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (recipient_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "notification_preferences_own_all" ON public.notification_preferences;
CREATE POLICY "notification_preferences_own_all"
    ON public.notification_preferences FOR ALL TO authenticated
    USING (user_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (user_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "agent_logs_select_own_or_admin" ON public.agent_execution_logs;
CREATE POLICY "agent_logs_select_own_or_admin"
    ON public.agent_execution_logs FOR SELECT TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "ai_agents_select_auth" ON public.ai_agents;
CREATE POLICY "ai_agents_select_auth"
    ON public.ai_agents FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "ai_agents_admin_manage" ON public.ai_agents;
CREATE POLICY "ai_agents_admin_manage"
    ON public.ai_agents FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "agent_executions_select_own_or_admin" ON public.agent_executions;
CREATE POLICY "agent_executions_select_own_or_admin"
    ON public.agent_executions FOR SELECT TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "workflow_definitions_select_auth" ON public.workflow_definitions;
CREATE POLICY "workflow_definitions_select_auth"
    ON public.workflow_definitions FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "workflow_definitions_admin_manage" ON public.workflow_definitions;
CREATE POLICY "workflow_definitions_admin_manage"
    ON public.workflow_definitions FOR ALL TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "workflow_executions_select_own_or_admin" ON public.workflow_executions;
CREATE POLICY "workflow_executions_select_own_or_admin"
    ON public.workflow_executions FOR SELECT TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "workflow_steps_select_own_or_admin" ON public.workflow_execution_steps;
CREATE POLICY "workflow_steps_select_own_or_admin"
    ON public.workflow_execution_steps FOR SELECT TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR EXISTS (
            SELECT 1 FROM public.workflow_executions we
            WHERE we.id = workflow_execution_id AND we.actor_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "approval_requests_select_scoped" ON public.approval_requests;
CREATE POLICY "approval_requests_select_scoped"
    ON public.approval_requests FOR SELECT TO authenticated
    USING (
        public.current_user_role() = 'admin'
        OR target_user_id = auth.uid()
        OR requested_by = auth.uid()
    );

DROP POLICY IF EXISTS "approval_requests_update_scoped" ON public.approval_requests;
CREATE POLICY "approval_requests_update_scoped"
    ON public.approval_requests FOR UPDATE TO authenticated
    USING (public.current_user_role() = 'admin' OR target_user_id = auth.uid());

-- Enable Supabase Realtime safely for notifications table
DO $$
BEGIN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
EXCEPTION
    WHEN duplicate_object THEN NULL;
    WHEN undefined_object THEN NULL;
END $$;

DROP POLICY IF EXISTS "audit_logs_select_admin_only" ON public.audit_logs;
CREATE POLICY "audit_logs_select_admin_only"
    ON public.audit_logs FOR SELECT TO authenticated
    USING (public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "idempotency_select_own" ON public.idempotency_records;
CREATE POLICY "idempotency_select_own"
    ON public.idempotency_records FOR SELECT TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');
