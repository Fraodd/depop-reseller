-- Depop Reseller SQLite schema (v1)

PRAGMA user_version = 1;

CREATE TABLE IF NOT EXISTS listings (
    listing_id TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    title TEXT,
    brand TEXT,
    condition TEXT,
    currency TEXT DEFAULT 'USD',
    latest_price_cents INTEGER,
    latest_likes INTEGER,
    keyword_last_seen TEXT,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_listings_keyword ON listings(keyword_last_seen);
CREATE INDEX IF NOT EXISTS idx_listings_updated ON listings(updated_at);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    keyword TEXT NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT,
    rows_ingested INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_runs_keyword ON scrape_runs(keyword);
CREATE INDEX IF NOT EXISTS idx_runs_started ON scrape_runs(started_at);

CREATE TABLE IF NOT EXISTS price_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    likes INTEGER,
    keyword TEXT,
    scrape_run_id INTEGER,
    FOREIGN KEY (listing_id) REFERENCES listings(listing_id),
    FOREIGN KEY (scrape_run_id) REFERENCES scrape_runs(id)
);

CREATE INDEX IF NOT EXISTS idx_obs_listing ON price_observations(listing_id);
CREATE INDEX IF NOT EXISTS idx_obs_time ON price_observations(observed_at);
CREATE INDEX IF NOT EXISTS idx_obs_keyword ON price_observations(keyword);
