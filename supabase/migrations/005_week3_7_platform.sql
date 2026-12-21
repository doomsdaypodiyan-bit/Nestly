-- Nestly Weeks 3-7 Platform Migration
-- Adds AI suggestion metadata, procurement snapshot tracking, notifications,
-- agent execution logs, audit logs, and idempotency records.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Complaints: separate AI suggestions and resolution confirmation
ALTER TABLE public.complaints
    ADD COLUMN IF NOT EXISTS ai_suggested_category TEXT,
    ADD COLUMN IF NOT EXISTS ai_confidence NUMERIC(4,3),
    ADD COLUMN IF NOT EXISTS ai_reason TEXT,
    ADD COLUMN IF NOT EXISTS resolution_confirmed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS resolution_confirmed_at TIMESTAMPTZ;

-- 2. Group orders: price/quantity snapshot hash to detect stale approvals
ALTER TABLE public.group_orders
    ADD COLUMN IF NOT EXISTS price_snapshot_hash TEXT;

-- 3. Bookings: reminder tracking
ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS reminder_sent_at TIMESTAMPTZ;

-- 4. Notifications (in-app + clearly labeled development email sink)
CREATE TABLE IF NOT EXISTS public.notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recipient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    channel TEXT NOT NULL DEFAULT 'in_app'
        CHECK (channel IN ('in_app', 'email_sink')),
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'sent'
        CHECK (delivery_status IN ('sent', 'simulated_sink', 'failed')),
    safe_error_details TEXT,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    read_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_notifications_recipient_sent
    ON public.notifications(recipient_id, sent_at DESC);

-- 5. Agent Execution Logs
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

-- 6. Audit Logs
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

-- 7. Idempotency Records (prevents duplicate write tool executions)
CREATE TABLE IF NOT EXISTS public.idempotency_records (
    idempotency_key TEXT PRIMARY KEY,
    actor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    result_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);
