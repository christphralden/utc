-- Migration: 001_initial_schema
-- Description: Initial database schema with entries, config, and currency_rates tables
--
-- UP
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_time TEXT NOT NULL,
    end_time TEXT,
    description TEXT,
    rate REAL,
    currency TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS currency_rates (
    base_currency TEXT NOT NULL,
    target_currency TEXT NOT NULL,
    rate REAL NOT NULL,
    cached_at TEXT NOT NULL,
    PRIMARY KEY (base_currency, target_currency, cached_at)
);

CREATE INDEX IF NOT EXISTS idx_entries_times ON entries(start_time, end_time);
CREATE INDEX IF NOT EXISTS idx_currency_rates_lookup ON currency_rates(base_currency, target_currency, cached_at);

-- DOWN
DROP INDEX IF EXISTS idx_currency_rates_lookup;
DROP INDEX IF EXISTS idx_entries_times;
DROP TABLE IF EXISTS currency_rates;
DROP TABLE IF EXISTS config;
DROP TABLE IF EXISTS entries;
