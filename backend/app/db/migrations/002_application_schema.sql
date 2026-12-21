
-- =========================================================
-- TWIGGY GENIE: APPLICATION DATABASE SCHEMA
-- Migration: 002_application_schema.sql
-- =========================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------
-- 1. USERS
-- Clerk remains responsible for authentication.
-- The user ID here is the Clerk user ID.
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE,
    full_name TEXT,
    phone TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.user_profiles (
    user_id TEXT PRIMARY KEY
        REFERENCES public.users(id) ON DELETE CASCADE,

    dietary_preferences JSONB NOT NULL DEFAULT '[]'::JSONB,
    allergens JSONB NOT NULL DEFAULT '[]'::JSONB,

    city TEXT,
    budget_min NUMERIC(10, 2),
    budget_max NUMERIC(10, 2),

    delivery_address TEXT,
    delivery_lat DOUBLE PRECISION,
    delivery_lng DOUBLE PRECISION,

    additional_preferences JSONB NOT NULL DEFAULT '{}'::JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (jsonb_typeof(dietary_preferences) = 'array'),
    CHECK (jsonb_typeof(allergens) = 'array'),
    CHECK (budget_min IS NULL OR budget_min >= 0),
    CHECK (budget_max IS NULL OR budget_max >= 0),
    CHECK (
        budget_min IS NULL OR budget_max IS NULL
        OR budget_min <= budget_max
    )
);

-- ---------------------------------------------------------
-- 2. CARTS
-- One active cart per user.
-- Each cart belongs to one restaurant.
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id TEXT NOT NULL
        REFERENCES public.users(id) ON DELETE CASCADE,

    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id) ON DELETE RESTRICT,

    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'checked_out', 'abandoned')),

    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_cart_per_user
ON public.carts(user_id)
WHERE status = 'active';

CREATE INDEX IF NOT EXISTS idx_carts_user_id
ON public.carts(user_id);

CREATE TABLE IF NOT EXISTS public.cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    cart_id UUID NOT NULL
        REFERENCES public.carts(id) ON DELETE CASCADE,

    dish_id TEXT NOT NULL
        REFERENCES public.dishes(id) ON DELETE RESTRICT,

    quantity INTEGER NOT NULL
        CHECK (quantity BETWEEN 1 AND 20),

    unit_price NUMERIC(10, 2) NOT NULL
        CHECK (unit_price >= 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (cart_id, dish_id)
);

CREATE INDEX IF NOT EXISTS idx_cart_items_cart_id
ON public.cart_items(cart_id);

-- ---------------------------------------------------------
-- 3. ORDERS
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id TEXT NOT NULL
        REFERENCES public.users(id) ON DELETE RESTRICT,

    cart_id UUID UNIQUE
        REFERENCES public.carts(id) ON DELETE RESTRICT,

    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id) ON DELETE RESTRICT,

    status TEXT NOT NULL DEFAULT 'placed'
        CHECK (status IN (
            'placed',
            'confirmed',
            'preparing',
            'ready',
            'out_for_delivery',
            'delivered',
            'cancelled'
        )),

    subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
    delivery_fee NUMERIC(10, 2) NOT NULL DEFAULT 0
        CHECK (delivery_fee >= 0),
    total_amount NUMERIC(10, 2) NOT NULL
        CHECK (total_amount >= 0),

    delivery_address TEXT NOT NULL,
    delivery_lat DOUBLE PRECISION,
    delivery_lng DOUBLE PRECISION,

    estimated_delivery_minutes INTEGER,

    payment_method TEXT NOT NULL DEFAULT 'simulated',
    payment_status TEXT NOT NULL DEFAULT 'simulated_paid'
        CHECK (payment_status IN (
            'pending',
            'simulated_paid',
            'paid',
            'failed',
            'refunded'
        )),

    idempotency_key TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (user_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_orders_user_id
ON public.orders(user_id);

CREATE INDEX IF NOT EXISTS idx_orders_status
ON public.orders(status);

CREATE INDEX IF NOT EXISTS idx_orders_created_at
ON public.orders(created_at DESC);

CREATE TABLE IF NOT EXISTS public.order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    order_id UUID NOT NULL
        REFERENCES public.orders(id) ON DELETE CASCADE,

    dish_id TEXT
        REFERENCES public.dishes(id) ON DELETE SET NULL,

    dish_name TEXT NOT NULL,
    veg_type TEXT NOT NULL
        CHECK (veg_type IN ('veg', 'egg', 'nonveg')),

    quantity INTEGER NOT NULL CHECK (quantity > 0),

    unit_price NUMERIC(10, 2) NOT NULL
        CHECK (unit_price >= 0),

    line_total NUMERIC(10, 2) NOT NULL
        CHECK (line_total >= 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_items_order_id
ON public.order_items(order_id);

CREATE TABLE IF NOT EXISTS public.order_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    order_id UUID NOT NULL
        REFERENCES public.orders(id) ON DELETE CASCADE,

    previous_status TEXT,
    new_status TEXT NOT NULL,

    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_status_history_order_id
ON public.order_status_history(order_id);

-- ---------------------------------------------------------
-- 4. MCP TOKENS
-- Store token hashes, never raw tokens.
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.mcp_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id TEXT NOT NULL
        REFERENCES public.users(id) ON DELETE CASCADE,

    token_hash TEXT NOT NULL UNIQUE,

    label TEXT,
    scopes JSONB NOT NULL DEFAULT '[]'::JSONB,

    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (jsonb_typeof(scopes) = 'array')
);

CREATE INDEX IF NOT EXISTS idx_mcp_tokens_user_id
ON public.mcp_tokens(user_id);

-- ---------------------------------------------------------
-- 5. ORDER CONFIRMATIONS
-- Bind confirmation to user, cart version and cart snapshot.
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.order_confirmations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id TEXT NOT NULL
        REFERENCES public.users(id) ON DELETE CASCADE,

    cart_id UUID NOT NULL
        REFERENCES public.carts(id) ON DELETE CASCADE,

    cart_version INTEGER NOT NULL,

    cart_snapshot_hash TEXT NOT NULL,

    total_amount NUMERIC(10, 2) NOT NULL
        CHECK (total_amount >= 0),

    confirmation_type TEXT NOT NULL DEFAULT 'order'
        CHECK (confirmation_type IN ('order', 'high_value_order')),

    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,

    order_id UUID
        REFERENCES public.orders(id) ON DELETE SET NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_confirmations_user_id
ON public.order_confirmations(user_id);

CREATE INDEX IF NOT EXISTS idx_order_confirmations_cart_id
ON public.order_confirmations(cart_id);

-- ---------------------------------------------------------
-- 6. SYSTEM PROMPTS
-- Versioned prompts with one active version per prompt key.
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.system_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    prompt_key TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),

    content TEXT NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (prompt_key, version)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_prompt_per_key
ON public.system_prompts(prompt_key)
WHERE is_active = TRUE;

-- ---------------------------------------------------------
-- 7. CONVERSATIONS
-- ---------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id TEXT NOT NULL
        REFERENCES public.users(id) ON DELETE CASCADE,

    title TEXT,

    channel TEXT NOT NULL DEFAULT 'web'
        CHECK (channel IN ('web', 'mcp', 'evaluation')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conversations_user_id
ON public.conversations(user_id);

CREATE TABLE IF NOT EXISTS public.chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    conversation_id UUID NOT NULL
        REFERENCES public.conversations(id) ON DELETE CASCADE,

    role TEXT NOT NULL
        CHECK (role IN ('system', 'user', 'assistant', 'tool')),

    content TEXT,

    tool_name TEXT,
    tool_call_id TEXT,

    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id
ON public.chat_messages(conversation_id, created_at);

-- ---------------------------------------------------------
-- 8. ENABLE ROW LEVEL SECURITY
-- Backend accesses the database using its secret key.
-- No direct browser database access is required.
-- ---------------------------------------------------------

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cart_items ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_status_history ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.mcp_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_confirmations ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.system_prompts ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;
