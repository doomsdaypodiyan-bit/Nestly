-- Nestly Sprint 1 Row-Level Security (RLS) Policies
-- Ensures residents can only read/create their own permitted records and cannot escalate roles.

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.apartments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resident_apartments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.technicians ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.complaints ENABLE ROW LEVEL SECURITY;

-- Helper functions (SECURITY DEFINER avoids infinite recursion in RLS policies)
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT role FROM public.profiles WHERE id = auth.uid();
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
        WHERE ra.resident_id = auth.uid()
          AND ra.apartment_id = target_apartment_id
          AND ra.active_from <= timezone('utc', now())
          AND (ra.active_to IS NULL OR ra.active_to > timezone('utc', now()))
    );
$$;

-- Prevent non-admin authenticated users from changing their own role
CREATE OR REPLACE FUNCTION public.prevent_role_escalation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF NEW.role IS DISTINCT FROM OLD.role THEN
        -- Allow service_role / postgres migrations (auth.uid() IS NULL) or admins
        IF auth.uid() IS NOT NULL AND public.current_user_role() <> 'admin' THEN
            RAISE EXCEPTION 'Only administrators can change user roles';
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

-- 1. Profiles policies
DROP POLICY IF EXISTS "profiles_select_own_or_admin" ON public.profiles;
CREATE POLICY "profiles_select_own_or_admin"
    ON public.profiles FOR SELECT
    TO authenticated
    USING (id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "profiles_update_own_or_admin" ON public.profiles;
CREATE POLICY "profiles_update_own_or_admin"
    ON public.profiles FOR UPDATE
    TO authenticated
    USING (id = auth.uid() OR public.current_user_role() = 'admin')
    WITH CHECK (id = auth.uid() OR public.current_user_role() = 'admin');

-- 2. Apartments policies
DROP POLICY IF EXISTS "apartments_select_member_or_staff" ON public.apartments;
CREATE POLICY "apartments_select_member_or_staff"
    ON public.apartments FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() IN ('admin', 'security')
        OR public.is_active_resident_of(id)
    );

DROP POLICY IF EXISTS "apartments_admin_manage" ON public.apartments;
CREATE POLICY "apartments_admin_manage"
    ON public.apartments FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

-- 3. Resident <-> Apartments policies
DROP POLICY IF EXISTS "resident_apartments_select_own_or_admin" ON public.resident_apartments;
CREATE POLICY "resident_apartments_select_own_or_admin"
    ON public.resident_apartments FOR SELECT
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "resident_apartments_admin_manage" ON public.resident_apartments;
CREATE POLICY "resident_apartments_admin_manage"
    ON public.resident_apartments FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

-- 4. Technicians policies
DROP POLICY IF EXISTS "technicians_select_self_or_admin" ON public.technicians;
CREATE POLICY "technicians_select_self_or_admin"
    ON public.technicians FOR SELECT
    TO authenticated
    USING (profile_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "technicians_admin_manage" ON public.technicians;
CREATE POLICY "technicians_admin_manage"
    ON public.technicians FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');

-- 5. Complaints policies
DROP POLICY IF EXISTS "complaints_select_own_or_admin" ON public.complaints;
CREATE POLICY "complaints_select_own_or_admin"
    ON public.complaints FOR SELECT
    TO authenticated
    USING (resident_id = auth.uid() OR public.current_user_role() = 'admin');

DROP POLICY IF EXISTS "complaints_insert_own_active_apartment" ON public.complaints;
CREATE POLICY "complaints_insert_own_active_apartment"
    ON public.complaints FOR INSERT
    TO authenticated
    WITH CHECK (
        resident_id = auth.uid()
        AND public.current_user_role() = 'resident'
        AND public.is_active_resident_of(apartment_id)
    );

DROP POLICY IF EXISTS "complaints_update_admin_only" ON public.complaints;
CREATE POLICY "complaints_update_admin_only"
    ON public.complaints FOR UPDATE
    TO authenticated
    USING (public.current_user_role() = 'admin')
    WITH CHECK (public.current_user_role() = 'admin');
