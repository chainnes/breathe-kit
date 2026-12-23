"""Deterministic synthetic indoor/outdoor air-quality telemetry.

All values are labeled synthetic. Patterns follow a daily cycle plus a
midday cooking bump and a late-afternoon outdoor particle rise so the
dashboard has something realistic to plot without hardware.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

DEVICES = (
    {
        "device_id": "bk-indoor-01",
        "name": "Living room node",
        "location": "indoor",
        "room": "living-room",
        "firmware": "sim-0.1.0",
    },
    {
        "device_id": "bk-outdoor-01",
        "name": "Porch node",
        "location": "outdoor",
        "room": "porch",
        "firmware": "sim-0.1.0",
    },
)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def generate_reading(device: dict, when: datetime, rng: random.Random | None = None) -> dict:
    rng = rng or random.Random(0)
    hour = when.hour + when.minute / 60.0
    day_wave = math.sin((hour - 7) / 24 * 2 * math.pi)
    evening = math.exp(-((hour - 19) ** 2) / 8)
    cooking = math.exp(-((hour - 12.5) ** 2) / 1.4)
    commute = math.exp(-((hour - 8) ** 2) / 2.2) + math.exp(-((hour - 17.5) ** 2) / 2.4)

    if device["location"] == "outdoor":
        pm25 = 8 + 10 * commute + 6 * evening + rng.uniform(-1.2, 1.2)
        pm10 = pm25 * 1.7 + 6 + rng.uniform(-2, 2)
        co2 = 415 + 12 * day_wave + rng.uniform(-4, 4)
        temperature = 14 + 8 * math.sin((hour - 9) / 24 * 2 * math.pi) + rng.uniform(-0.4, 0.4)
        humidity = 62 - 10 * day_wave + rng.uniform(-2, 2)
    else:
        outdoor_pm = 8 + 10 * commute + 6 * evening
        pm25 = 6 + 0.45 * outdoor_pm + 18 * cooking + 3 * evening + rng.uniform(-0.8, 0.8)
        pm10 = pm25 * 1.45 + 4 + rng.uniform(-1.5, 1.5)
        occupancy = 0.55 + 0.45 * math.sin((hour - 8) / 24 * 2 * math.pi)
        co2 = 520 + 480 * occupancy + 220 * evening + 80 * cooking + rng.uniform(-15, 15)
        temperature = 21.5 + 1.4 * day_wave + 0.6 * cooking + rng.uniform(-0.2, 0.2)
        humidity = 46 + 6 * cooking + 3 * evening + rng.uniform(-1.5, 1.5)

    battery = _clamp(92 - (when.timetuple().tm_yday % 7) * 1.4 + rng.uniform(-0.4, 0.4), 15, 100)
    rssi = int(_clamp(-58 + rng.uniform(-8, 6), -90, -40))

    return {
        "device_id": device["device_id"],
        "name": device["name"],
        "location": device["location"],
        "room": device["room"],
        "pm25": round(_clamp(pm25, 0.5, 400), 1),
        "pm10": round(_clamp(pm10, 1.0, 600), 1),
        "co2": round(_clamp(co2, 400, 3500), 0),
        "temperature": round(_clamp(temperature, -10, 42), 1),
        "humidity": round(_clamp(humidity, 15, 95), 1),
        "battery": round(battery, 1),
        "rssi": rssi,
        "firmware": device["firmware"],
        "synthetic": True,
        "recorded_at": when.astimezone(timezone.utc).replace(microsecond=0).isoformat(),
    }


def generate_history(hours: int = 24, interval_minutes: int = 15, seed: int = 42, end: datetime | None = None) -> list[dict]:
    rng = random.Random(seed)
    end = end or datetime.now(timezone.utc).replace(second=0, microsecond=0)
    start = end - timedelta(hours=hours)
    readings: list[dict] = []
    cursor = start
    while cursor <= end:
        for device in DEVICES:
            readings.append(generate_reading(device, cursor, rng))
        cursor += timedelta(minutes=interval_minutes)
    return readings


def generate_now(seed: int | None = None) -> list[dict]:
    rng = random.Random(seed if seed is not None else int(datetime.now(timezone.utc).timestamp()) // 30)
    now = datetime.now(timezone.utc)
    return [generate_reading(device, now, rng) for device in DEVICES]
