-- Nestly AI-Powered Grocery & Group Purchasing Marketplace Migration (012)

-- 1. Grocery Categories
CREATE TABLE IF NOT EXISTS public.grocery_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- 2. Grocery Products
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

-- 3. Inventory (1-to-1 with grocery_products)
CREATE TABLE IF NOT EXISTS public.inventory (
    product_id UUID PRIMARY KEY REFERENCES public.grocery_products(id) ON DELETE CASCADE,
    stock_quantity NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    reserved_quantity NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (reserved_quantity >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- 4. Shopping Carts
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

-- 5. Individual Grocery Orders & Line Items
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

-- 6. Intelligent Group Purchase Campaigns, Items & Participants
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
