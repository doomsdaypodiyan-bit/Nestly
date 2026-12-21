-- Nestly Weeks 3-7 Row-Level Security Policies

ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_execution_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.idempotency_records ENABLE ROW LEVEL SECURITY;

-- Notifications: users read/mark-read own notifications; admin reads all
DROP POLICY IF EXISTS "notifications_select_own_or_admin" ON public.notifications;
CREATE POLICY "notifications_select_own_or_admin"
    ON public.notifications FOR SELECT
    TO authenticated
    USING (recipient_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "notifications_update_own_read" ON public.notifications;
CREATE POLICY "notifications_update_own_read"
    ON public.notifications FOR UPDATE
    TO authenticated
    USING (recipient_id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (recipient_id = auth.uid() OR public.current_user_role() = 'admin');

-- Agent execution logs: actor reads own traces; admin reads all
DROP POLICY IF EXISTS "agent_logs_select_own_or_admin" ON public.agent_execution_logs;
CREATE POLICY "agent_logs_select_own_or_admin"
    ON public.agent_execution_logs FOR SELECT
    TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');

-- Audit logs: admin only
DROP POLICY IF EXISTS "audit_logs_select_admin_only" ON public.audit_logs;
CREATE POLICY "audit_logs_select_admin_only"
    ON public.audit_logs FOR SELECT
    TO authenticated
    USING (public.current_user_role() = 'admin');

-- Idempotency records: actor reads own
DROP POLICY IF EXISTS "idempotency_select_own" ON public.idempotency_records;
CREATE POLICY "idempotency_select_own"
    ON public.idempotency_records FOR SELECT
    TO authenticated
    USING (actor_id = auth.uid() OR public.current_user_role() = 'admin');
