from backend.alerts import evaluate_reading, filtration_recommendation, ventilation_recommendation


INDOOR_CLEAN = {
    "location": "indoor",
    "pm25": 6.0,
    "pm10": 12.0,
    "co2": 620,
    "temperature": 22.0,
    "humidity": 45.0,
}

INDOOR_STUFFY = {
    "location": "indoor",
    "pm25": 9.0,
    "pm10": 16.0,
    "co2": 1280,
    "temperature": 23.0,
    "humidity": 48.0,
}

OUTDOOR_CLEAN = {
    "location": "outdoor",
    "pm25": 7.0,
    "pm10": 14.0,
    "co2": 418,
    "temperature": 16.0,
    "humidity": 60.0,
}

OUTDOOR_DIRTY = {
    "location": "outdoor",
    "pm25": 62.0,
    "pm10": 90.0,
    "co2": 430,
    "temperature": 18.0,
    "humidity": 55.0,
}


def test_clean_indoor_has_no_alerts():
    result = evaluate_reading(INDOOR_CLEAN, OUTDOOR_CLEAN)
    assert result["status"] == "ok"
    assert result["alerts"] == []
    assert result["aqi"]["slug"] == "good"


def test_high_pm25_creates_alert():
    reading = dict(INDOOR_CLEAN, pm25=42.0, pm10=50.0)
    result = evaluate_reading(reading, OUTDOOR_CLEAN)
    kinds = {item["kind"] for item in result["alerts"]}
    assert "pm25" in kinds
    assert result["status"] in {"alert", "critical"}
    assert result["filtration"]["needed"] is True


def test_ventilate_when_co2_high_and_outdoor_ok():
    advice = ventilation_recommendation(INDOOR_STUFFY, OUTDOOR_CLEAN)
    assert advice["action"] == "ventilate"


def test_keep_windows_closed_when_outdoor_dirty():
    advice = ventilation_recommendation(INDOOR_STUFFY, OUTDOOR_DIRTY)
    assert advice["action"] == "mechanical"
    outdoor_advice = ventilation_recommendation(OUTDOOR_DIRTY, None)
    assert outdoor_advice["action"] == "keep_closed"


def test_filtration_needed_above_who_guideline():
    rec = filtration_recommendation(dict(INDOOR_CLEAN, pm25=18.0), OUTDOOR_CLEAN)
    assert rec["needed"] is True
