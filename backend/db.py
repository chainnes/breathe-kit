"""SQLite persistence for Breathe Kit telemetry."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB = Path(os.getenv("BREATHE_DB_PATH", "data/breathe.db"))

SCHEMA = """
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
    payload_json TEXT NOT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(device_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reading_id INTEGER NOT NULL,
    device_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    severity TEXT NOT NULL,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    FOREIGN KEY (reading_id) REFERENCES readings(id)
);

CREATE INDEX IF NOT EXISTS idx_readings_device_time ON readings(device_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_readings_time ON readings(recorded_at);
CREATE INDEX IF NOT EXISTS idx_alerts_time ON alerts(recorded_at);
"""


def db_path() -> Path:
    path = Path(os.getenv("BREATHE_DB_PATH", str(DEFAULT_DB)))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def upsert_device(conn: sqlite3.Connection, reading: dict) -> None:
    name = reading.get("name") or reading["device_id"]
    conn.execute(
        """
        INSERT INTO devices (device_id, name, location, room, firmware, last_seen)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(device_id) DO UPDATE SET
            name=excluded.name,
            location=excluded.location,
            room=excluded.room,
            firmware=excluded.firmware,
            last_seen=excluded.last_seen
        """,
        (
            reading["device_id"],
            name,
            reading["location"],
            reading["room"],
            reading.get("firmware"),
            reading["recorded_at"],
        ),
    )


def insert_reading(reading: dict, evaluation: dict) -> int:
    init_db()
    aqi = evaluation["aqi"]
    with connect() as conn:
        upsert_device(conn, reading)
        cur = conn.execute(
            """
            INSERT INTO readings (
                device_id, recorded_at, location, room, pm25, pm10, co2,
                temperature, humidity, battery, rssi, firmware, synthetic,
                aqi, aqi_label, aqi_slug, dominant_pollutant, status, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reading["device_id"],
                reading["recorded_at"],
                reading["location"],
                reading["room"],
                reading["pm25"],
                reading["pm10"],
                reading["co2"],
                reading["temperature"],
                reading["humidity"],
                reading.get("battery"),
                reading.get("rssi"),
                reading.get("firmware"),
                1 if reading.get("synthetic", True) else 0,
                aqi["aqi"],
                aqi["label"],
                aqi["slug"],
                aqi["dominant_pollutant"],
                evaluation["status"],
                json.dumps({"reading": reading, "evaluation": evaluation}),
            ),
        )
        reading_id = int(cur.lastrowid)
        for alert in evaluation.get("alerts") or []:
            conn.execute(
                """
                INSERT INTO alerts (reading_id, device_id, recorded_at, severity, kind, message)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    reading_id,
                    reading["device_id"],
                    reading["recorded_at"],
                    alert["severity"],
                    alert["kind"],
                    alert["message"],
                ),
            )
        return reading_id


def _row_to_reading(row: sqlite3.Row) -> dict[str, Any]:
    payload = json.loads(row["payload_json"])
    reading = payload.get("reading", {})
    evaluation = payload.get("evaluation", {})
    return {
        "id": row["id"],
        "device_id": row["device_id"],
        "recorded_at": row["recorded_at"],
        "location": row["location"],
        "room": row["room"],
        "pm25": row["pm25"],
        "pm10": row["pm10"],
        "co2": row["co2"],
        "temperature": row["temperature"],
        "humidity": row["humidity"],
        "battery": row["battery"],
        "rssi": row["rssi"],
        "firmware": row["firmware"],
        "synthetic": bool(row["synthetic"]),
        "aqi": row["aqi"],
        "aqi_label": row["aqi_label"],
        "aqi_slug": row["aqi_slug"],
        "dominant_pollutant": row["dominant_pollutant"],
        "status": row["status"],
        "evaluation": evaluation,
        "name": reading.get("name"),
    }


def list_devices() -> list[dict]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT device_id, name, location, room, firmware, last_seen FROM devices ORDER BY location, room"
        ).fetchall()
    return [dict(row) for row in rows]


def latest_by_device() -> list[dict]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT r.* FROM readings r
            INNER JOIN (
                SELECT device_id, MAX(id) AS max_id
                FROM readings
                GROUP BY device_id
            ) latest ON r.id = latest.max_id
            ORDER BY r.location, r.room
            """
        ).fetchall()
    return [_row_to_reading(row) for row in rows]


def list_readings(device_id: str | None = None, limit: int = 120) -> list[dict]:
    init_db()
    limit = max(1, min(int(limit), 1000))
    with connect() as conn:
        if device_id:
            rows = conn.execute(
                """
                SELECT * FROM readings
                WHERE device_id = ?
                ORDER BY recorded_at DESC, id DESC
                LIMIT ?
                """,
                (device_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM readings
                ORDER BY recorded_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    items = [_row_to_reading(row) for row in rows]
    items.reverse()
    return items


def list_alerts(limit: int = 40) -> list[dict]:
    init_db()
    limit = max(1, min(int(limit), 200))
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, reading_id, device_id, recorded_at, severity, kind, message
            FROM alerts
            ORDER BY recorded_at DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def latest_pair() -> dict:
    """Return the newest indoor and outdoor readings, if present."""
    latest = latest_by_device()
    indoor = next((item for item in latest if item["location"] == "indoor"), None)
    outdoor = next((item for item in latest if item["location"] == "outdoor"), None)
    return {"indoor": indoor, "outdoor": outdoor, "devices": latest}


def reading_count() -> int:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM readings").fetchone()
    return int(row["n"])


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
