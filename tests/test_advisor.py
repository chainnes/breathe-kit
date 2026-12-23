from backend.advisor import advise, offline_advice
from backend.alerts import evaluate_reading


SNAPSHOT = {
    "indoor": {
        "location": "indoor",
        "pm25": 18.5,
        "pm10": 27.0,
        "co2": 1180,
        "temperature": 22.4,
        "humidity": 47.0,
    },
    "outdoor": {
        "location": "outdoor",
        "pm25": 11.0,
        "pm10": 19.0,
        "co2": 420,
        "temperature": 15.0,
        "humidity": 61.0,
    },
    "synthetic": True,
}


def test_offline_advice_is_deterministic():
    SNAPSHOT["evaluation"] = evaluate_reading(SNAPSHOT["indoor"], SNAPSHOT["outdoor"])
    first = offline_advice(SNAPSHOT)
    second = offline_advice(SNAPSHOT)
    assert first == second
    assert first["source"] == "offline"
    assert "AQI" in first["headline"]
    assert first["next_step"]
    assert first["advice"]


def test_advise_falls_back_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    SNAPSHOT["evaluation"] = evaluate_reading(SNAPSHOT["indoor"], SNAPSHOT["outdoor"])
    result = advise(SNAPSHOT)
    assert result["source"] == "offline"
    assert result["fallback_reason"] == "no_api_key"


def test_advise_falls_back_when_llm_errors(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:9")
    SNAPSHOT["evaluation"] = evaluate_reading(SNAPSHOT["indoor"], SNAPSHOT["outdoor"])
    result = advise(SNAPSHOT)
    assert result["source"] == "offline"
    assert result["fallback_reason"].startswith("llm_error:")
