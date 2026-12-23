from backend.aqi import (
    category_for_aqi,
    co2_band,
    composite_aqi,
    humidity_band,
    pm10_aqi,
    pm25_aqi,
)


def test_pm25_good_breakpoint():
    assert pm25_aqi(0.0) == 0
    assert pm25_aqi(12.0) == 50
    assert category_for_aqi(pm25_aqi(8.0))["slug"] == "good"


def test_pm25_moderate_and_unhealthy():
    assert pm25_aqi(12.1) == 51
    assert 51 <= pm25_aqi(20.0) <= 100
    assert pm25_aqi(35.4) == 100
    assert pm25_aqi(55.4) == 150
    assert category_for_aqi(pm25_aqi(40.0))["slug"] == "usg"


def test_pm10_breakpoints():
    assert pm10_aqi(54) == 50
    assert pm10_aqi(55) == 51
    assert pm10_aqi(154) == 100


def test_composite_uses_worst_pollutant():
    result = composite_aqi(8.0, 160)
    assert result["dominant_pollutant"] == "pm10"
    assert result["aqi"] == result["pm10_aqi"]
    assert result["aqi"] > 100


def test_comfort_bands():
    assert co2_band(650)["band"] == "fresh"
    assert co2_band(1200)["severity"] == "watch"
    assert co2_band(2100)["severity"] == "critical"
    assert humidity_band(45)["band"] == "comfortable"
    assert humidity_band(75)["band"] == "damp"
