-- Nestly Grocery Marketplace & Group Purchase Campaigns RLS Policies (013)

ALTER TABLE public.grocery_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shopping_carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.grocery_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_campaigns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.group_purchase_participants ENABLE ROW LEVEL SECURITY;

-- Public authenticated read for catalogue & campaigns; admin write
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

-- Shopping cart: strictly own resident
DROP POLICY IF EXISTS "shopping_carts_own_all" ON public.shopping_carts;
CREATE POLICY "shopping_carts_own_all"
    ON public.shopping_carts FOR ALL TO authenticated
    USING (resident_id = auth.uid())
    WITH CHECK (resident_id = auth.uid());

-- Individual grocery orders: own resident or admin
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

-- Group campaigns: authenticated view, admin manage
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
