
-- Migration 001: Restaurant and dish dataset

CREATE TABLE IF NOT EXISTS public.restaurants (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    rating NUMERIC(3, 2),
    open_hours TEXT,
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    price_band SMALLINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT restaurants_price_band_check
        CHECK (price_band IS NULL OR price_band BETWEEN 1 AND 4),

    CONSTRAINT restaurants_rating_check
        CHECK (rating IS NULL OR rating BETWEEN 0 AND 5)
);


CREATE TABLE IF NOT EXISTS public.dishes (
    id TEXT PRIMARY KEY,

    restaurant_id TEXT NOT NULL
        REFERENCES public.restaurants(id)
        ON DELETE RESTRICT,

    name TEXT NOT NULL,

    veg_type TEXT NOT NULL
        CHECK (veg_type IN ('veg', 'egg', 'nonveg')),

    jain_friendly BOOLEAN NOT NULL DEFAULT FALSE,

    spice_level SMALLINT
        CHECK (spice_level BETWEEN 1 AND 5),

    allergens JSONB NOT NULL DEFAULT '[]'::JSONB,

    allergen_data_status TEXT NOT NULL DEFAULT 'verified'
        CHECK (allergen_data_status IN ('verified', 'unknown')),

    price NUMERIC(10, 2) NOT NULL
        CHECK (price >= 0),

    prep_minutes INTEGER NOT NULL
        CHECK (prep_minutes > 0),

    rating NUMERIC(3, 2)
        CHECK (rating IS NULL OR rating BETWEEN 0 AND 5),

    is_available BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT dishes_allergens_array_check
        CHECK (jsonb_typeof(allergens) = 'array')
);


-- Indexes for common restaurant and menu searches.
CREATE INDEX IF NOT EXISTS idx_restaurants_city
    ON public.restaurants(city);

CREATE INDEX IF NOT EXISTS idx_restaurants_cuisine
    ON public.restaurants(cuisine);

CREATE INDEX IF NOT EXISTS idx_dishes_restaurant_id
    ON public.dishes(restaurant_id);

CREATE INDEX IF NOT EXISTS idx_dishes_veg_type
    ON public.dishes(veg_type);

CREATE INDEX IF NOT EXISTS idx_dishes_allergens
    ON public.dishes USING GIN(allergens);


-- Backend uses its secret key. Browser clients should not
-- have unrestricted access to these dataset tables.
ALTER TABLE public.restaurants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dishes ENABLE ROW LEVEL SECURITY;
