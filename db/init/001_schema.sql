CREATE TABLE IF NOT EXISTS items (
    id text PRIMARY KEY,
    title text NOT NULL,
    description text NOT NULL,
    category text NOT NULL,
    brand text NOT NULL,
    price_cents integer NOT NULL CHECK (price_cents >= 0),
    popularity double precision NOT NULL,
    quality double precision NOT NULL,
    freshness_days integer NOT NULL,
    in_stock boolean NOT NULL DEFAULT true,
    locale text NOT NULL DEFAULT 'global',
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS item_tags (
    item_id text NOT NULL REFERENCES items (id) ON DELETE CASCADE,
    tag text NOT NULL,
    PRIMARY KEY (item_id, tag)
);

CREATE INDEX IF NOT EXISTS item_tags_tag_idx ON item_tags (tag);
CREATE INDEX IF NOT EXISTS items_category_idx ON items (category);

CREATE TABLE IF NOT EXISTS search_events (
    id bigserial PRIMARY KEY,
    kind text NOT NULL,
    marker text NOT NULL,
    query text NOT NULL DEFAULT '',
    item_id text NOT NULL DEFAULT '',
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS search_events_marker_idx ON search_events (marker);

CREATE TABLE IF NOT EXISTS recommendation_events (
    id bigserial PRIMARY KEY,
    kind text NOT NULL,
    marker text NOT NULL,
    query text NOT NULL DEFAULT '',
    item_id text NOT NULL DEFAULT '',
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS recommendation_events_marker_idx
    ON recommendation_events (marker);
