-- Nestly Security Portal Row-Level Security Policies

ALTER TABLE public.deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.security_alerts ENABLE ROW LEVEL SECURITY;

-- Deliveries: residents read/collect their own unit deliveries; security & admin manage all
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

-- Security alerts: security & admin only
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
