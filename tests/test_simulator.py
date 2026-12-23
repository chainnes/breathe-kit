from datetime import datetime, timezone

from simulator.generate import DEVICES, generate_history, generate_now, generate_reading


def test_generate_reading_is_labeled_synthetic():
    when = datetime(2026, 6, 1, 12, 30, tzinfo=timezone.utc)
    sample = generate_reading(DEVICES[0], when)
    assert sample["synthetic"] is True
    assert sample["device_id"] == "bk-indoor-01"
    assert sample["pm25"] > 0
    assert 400 <= sample["co2"] <= 3500
    assert 0 <= sample["humidity"] <= 100


def test_history_contains_both_locations():
    history = generate_history(hours=2, interval_minutes=30, seed=7)
    locations = {row["location"] for row in history}
    assert locations == {"indoor", "outdoor"}
    assert all(row["synthetic"] is True for row in history)
    assert len(history) >= 8


def test_generate_now_returns_pair():
    batch = generate_now(seed=1)
    assert len(batch) == 2
    assert {row["location"] for row in batch} == {"indoor", "outdoor"}
