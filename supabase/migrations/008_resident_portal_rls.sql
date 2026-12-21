-- Nestly Resident Portal Row-Level Security Policies

ALTER TABLE public.family_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_notices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.community_contacts ENABLE ROW LEVEL SECURITY;

-- Family members: residents manage only their own household entries; admins read all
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

-- Community info: all authenticated users read; admins publish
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
