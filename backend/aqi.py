"""EPA-style Air Quality Index helpers and indoor comfort bands."""

from __future__ import annotations

from typing import Iterable

# EPA PM2.5 breakpoints: (C_low, C_high, I_low, I_high)
PM25_BREAKPOINTS = (
    (0.0, 12.0, 0, 50),
    (12.1, 35.4, 51, 100),
    (35.5, 55.4, 101, 150),
    (55.5, 150.4, 151, 200),
    (150.5, 250.4, 201, 300),
    (250.5, 350.4, 301, 400),
    (350.5, 500.4, 401, 500),
)

# EPA PM10 breakpoints
PM10_BREAKPOINTS = (
    (0, 54, 0, 50),
    (55, 154, 51, 100),
    (155, 254, 101, 150),
    (255, 354, 151, 200),
    (355, 424, 201, 300),
    (425, 504, 301, 400),
    (505, 604, 401, 500),
)

AQI_CATEGORIES = (
    (0, 50, "Good", "good"),
    (51, 100, "Moderate", "moderate"),
    (101, 150, "Unhealthy for Sensitive Groups", "usg"),
    (151, 200, "Unhealthy", "unhealthy"),
    (201, 300, "Very Unhealthy", "very-unhealthy"),
    (301, 500, "Hazardous", "hazardous"),
)


def _truncate(value: float, decimals: int) -> float:
    factor = 10**decimals
    return int(value * factor) / factor


def _linear_aqi(concentration: float, breakpoints: Iterable[tuple]) -> int:
    if concentration < 0:
        concentration = 0.0
    last = None
    for c_low, c_high, i_low, i_high in breakpoints:
        last = (c_low, c_high, i_low, i_high)
        if c_low <= concentration <= c_high:
            if c_high == c_low:
                return int(i_high)
            aqi = ((i_high - i_low) / (c_high - c_low)) * (concentration - c_low) + i_low
            return int(round(aqi))
    if last is None:
        return 0
    # Above the published table: cap at 500.
    return 500


def pm25_aqi(pm25: float) -> int:
    """Convert PM2.5 µg/m³ to AQI using EPA 24-hour breakpoints."""
    return _linear_aqi(_truncate(float(pm25), 1), PM25_BREAKPOINTS)


def pm10_aqi(pm10: float) -> int:
    """Convert PM10 µg/m³ to AQI using EPA 24-hour breakpoints."""
    return _linear_aqi(_truncate(float(pm10), 0), PM10_BREAKPOINTS)


def category_for_aqi(aqi: int) -> dict:
    value = max(0, min(int(aqi), 500))
    for low, high, label, slug in AQI_CATEGORIES:
        if low <= value <= high:
            return {"aqi": value, "label": label, "slug": slug}
    return {"aqi": value, "label": "Hazardous", "slug": "hazardous"}


def composite_aqi(pm25: float, pm10: float) -> dict:
    """Overall AQI is the worst of PM2.5 and PM10 sub-indices."""
    sub_pm25 = pm25_aqi(pm25)
    sub_pm10 = pm10_aqi(pm10)
    overall = max(sub_pm25, sub_pm10)
    dominant = "pm25" if sub_pm25 >= sub_pm10 else "pm10"
    meta = category_for_aqi(overall)
    return {
        "aqi": overall,
        "label": meta["label"],
        "slug": meta["slug"],
        "dominant_pollutant": dominant,
        "pm25_aqi": sub_pm25,
        "pm10_aqi": sub_pm10,
    }


def co2_band(co2_ppm: float) -> dict:
    ppm = float(co2_ppm)
    if ppm < 800:
        return {"band": "fresh", "label": "Fresh air", "severity": "ok"}
    if ppm < 1000:
        return {"band": "acceptable", "label": "Acceptable", "severity": "ok"}
    if ppm < 1500:
        return {"band": "stuffy", "label": "Stuffy — ventilate", "severity": "watch"}
    if ppm < 2000:
        return {"band": "poor", "label": "Poor ventilation", "severity": "alert"}
    return {"band": "hazardous", "label": "Very high CO2", "severity": "critical"}


def humidity_band(humidity: float) -> dict:
    rh = float(humidity)
    if rh < 30:
        return {"band": "dry", "label": "Too dry", "severity": "watch"}
    if rh <= 60:
        return {"band": "comfortable", "label": "Comfortable", "severity": "ok"}
    if rh <= 70:
        return {"band": "humid", "label": "Humid", "severity": "watch"}
    return {"band": "damp", "label": "Too damp", "severity": "alert"}


def temperature_band(temp_c: float) -> dict:
    t = float(temp_c)
    if t < 16:
        return {"band": "cold", "label": "Cold", "severity": "watch"}
    if t <= 26:
        return {"band": "comfortable", "label": "Comfortable", "severity": "ok"}
    if t <= 30:
        return {"band": "warm", "label": "Warm", "severity": "watch"}
    return {"band": "hot", "label": "Hot", "severity": "alert"}
