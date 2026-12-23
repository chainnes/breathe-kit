"""Load labeled synthetic history into SQLite so the dashboard is populated."""

from __future__ import annotations

from backend.alerts import evaluate_reading
from backend.db import init_db, insert_reading, reading_count
from simulator.generate import generate_history


def seed_if_empty(hours: int = 24) -> int:
    init_db()
    if reading_count() > 0:
        return 0
    return seed(hours=hours)


def seed(hours: int = 24) -> int:
    init_db()
    history = generate_history(hours=hours, interval_minutes=15, seed=42)
    outdoor_latest = None
    written = 0
    for reading in history:
        if reading["location"] == "outdoor":
            outdoor_latest = reading
            evaluation = evaluate_reading(reading, None)
        else:
            evaluation = evaluate_reading(reading, outdoor_latest)
        insert_reading(reading, evaluation)
        written += 1
    return written


if __name__ == "__main__":
    count = seed()
    print(f"Seeded {count} synthetic readings.")
