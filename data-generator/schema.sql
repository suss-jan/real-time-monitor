-- Independent demo schema v2. All identifiers and market values are invented.
PRAGMA foreign_keys = ON;
CREATE TABLE source_clock (
    session_id TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    completed INTEGER NOT NULL CHECK (completed IN (0, 1))
);
CREATE TABLE target (
    target_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    exchange TEXT NOT NULL,
    algo TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('Buy','Sell')),
    qty INTEGER NOT NULL CHECK (qty > 0),
    created_at TEXT NOT NULL
);
CREATE TABLE expected_schedule (
    schedule_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL REFERENCES target(target_id),
    expected_at TEXT NOT NULL,
    expected_qty INTEGER NOT NULL CHECK (expected_qty >= 0)
);
CREATE TABLE work_order (
    workorder_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL REFERENCES target(target_id),
    schedule_id TEXT NOT NULL REFERENCES expected_schedule(schedule_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price REAL NOT NULL CHECK (price > 0),
    status TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    available_at TEXT NOT NULL CHECK (available_at >= generated_at)
);
CREATE TABLE target_metadata (
    target_id TEXT PRIMARY KEY REFERENCES target(target_id),
    currency TEXT NOT NULL,
    reference_price REAL NOT NULL CHECK (reference_price > 0),
    reference_at TEXT NOT NULL,
    client TEXT NOT NULL,
    account TEXT NOT NULL,
    flow_type TEXT NOT NULL,
    order_type TEXT NOT NULL,
    limit_price REAL,
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL,
    min_participation_pct REAL,
    max_participation_pct REAL,
    target_participation_pct REAL,
    parent_status TEXT NOT NULL
);
CREATE TABLE market_price (
    price_id TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    exchange TEXT NOT NULL,
    currency TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    available_at TEXT NOT NULL CHECK (available_at >= observed_at),
    price REAL NOT NULL CHECK (price > 0)
);
-- These indexes are created only on the NEW independent simulator database.
CREATE INDEX ix_work_generated ON work_order(generated_at, workorder_id);
CREATE INDEX ix_work_available ON work_order(available_at, workorder_id);
CREATE INDEX ix_schedule_target ON expected_schedule(target_id, expected_at);
CREATE INDEX ix_price_observed ON market_price(observed_at, price_id);
CREATE INDEX ix_price_available ON market_price(available_at, price_id);
CREATE INDEX ix_target_created ON target(created_at, target_id);
