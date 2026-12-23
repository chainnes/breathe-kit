-- Local SQLite schema used by backend/db.py (created automatically on startup).
-- See schema_supabase.sql for the hosted Postgres equivalent.

CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    room TEXT NOT NULL,
    firmware TEXT,
    last_seen TEXT
);

CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    location TEXT NOT NULL,
    room TEXT NOT NULL,
    pm25 REAL NOT NULL,
    pm10 REAL NOT NULL,
    co2 REAL NOT NULL,
    temperature REAL NOT NULL,
    humidity REAL NOT NULL,
    battery REAL,
    rssi INTEGER,
    firmware TEXT,
    synthetic INTEGER NOT NULL DEFAULT 1,
    aqi INTEGER NOT NULL,
    aqi_label TEXT NOT NULL,
    aqi_slug TEXT NOT NULL,
    dominant_pollutant TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reading_id INTEGER NOT NULL,
    device_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    severity TEXT NOT NULL,
    kind TEXT NOT NULL,
    message TEXT NOT NULL
);
