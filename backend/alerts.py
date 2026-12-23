"""Threshold alerts and ventilation / filtration recommendations."""

from __future__ import annotations

from backend.aqi import co2_band, composite_aqi, humidity_band, temperature_band

# Indoor action thresholds used by the kit firmware and backend.
THRESHOLDS = {
    "pm25_watch": 12.0,
    "pm25_alert": 35.4,
    "pm25_critical": 55.4,
    "pm10_watch": 54.0,
    "pm10_alert": 154.0,
    "co2_watch": 1000.0,
    "co2_alert": 1500.0,
    "co2_critical": 2000.0,
    "humidity_low": 30.0,
    "humidity_high": 70.0,
    "temp_low": 16.0,
    "temp_high": 30.0,
}


def evaluate_reading(reading: dict, outdoor: dict | None = None) -> dict:
    """Return alerts, ventilation advice, and filter advice for one reading."""
    pm25 = float(reading["pm25"])
    pm10 = float(reading["pm10"])
    co2 = float(reading["co2"])
    temperature = float(reading["temperature"])
    humidity = float(reading["humidity"])
    location = reading.get("location", "indoor")

    aqi = composite_aqi(pm25, pm10)
    co2_info = co2_band(co2)
    rh_info = humidity_band(humidity)
    temp_info = temperature_band(temperature)

    alerts: list[dict] = []

    if pm25 > THRESHOLDS["pm25_critical"]:
        alerts.append(_alert("critical", "pm25", f"PM2.5 is {pm25:.1f} µg/m³ — unhealthy air."))
    elif pm25 > THRESHOLDS["pm25_alert"]:
        alerts.append(_alert("alert", "pm25", f"PM2.5 is {pm25:.1f} µg/m³ — sensitive groups should take care."))
    elif pm25 > THRESHOLDS["pm25_watch"]:
        alerts.append(_alert("watch", "pm25", f"PM2.5 is {pm25:.1f} µg/m³ — above the WHO 24-hour guideline."))

    if pm10 > THRESHOLDS["pm10_alert"]:
        alerts.append(_alert("alert", "pm10", f"PM10 is {pm10:.0f} µg/m³ — coarse particle levels are high."))
    elif pm10 > THRESHOLDS["pm10_watch"]:
        alerts.append(_alert("watch", "pm10", f"PM10 is {pm10:.0f} µg/m³ — elevated coarse dust."))

    if location != "outdoor":
        if co2 >= THRESHOLDS["co2_critical"]:
            alerts.append(_alert("critical", "co2", f"CO2 is {co2:.0f} ppm — ventilate immediately."))
        elif co2 >= THRESHOLDS["co2_alert"]:
            alerts.append(_alert("alert", "co2", f"CO2 is {co2:.0f} ppm — open windows or run mechanical ventilation."))
        elif co2 >= THRESHOLDS["co2_watch"]:
            alerts.append(_alert("watch", "co2", f"CO2 is {co2:.0f} ppm — room air is getting stale."))

        if humidity < THRESHOLDS["humidity_low"]:
            alerts.append(_alert("watch", "humidity", f"Humidity is {humidity:.0f}% — air is dry."))
        elif humidity > THRESHOLDS["humidity_high"]:
            alerts.append(_alert("alert", "humidity", f"Humidity is {humidity:.0f}% — mold risk rises above 70%."))

        if temperature < THRESHOLDS["temp_low"]:
            alerts.append(_alert("watch", "temperature", f"Temperature is {temperature:.1f}°C — room is cold."))
        elif temperature > THRESHOLDS["temp_high"]:
            alerts.append(_alert("alert", "temperature", f"Temperature is {temperature:.1f}°C — room is hot."))

    ventilation = ventilation_recommendation(reading, outdoor)
    filtration = filtration_recommendation(reading, outdoor)

    severity_rank = {"ok": 0, "watch": 1, "alert": 2, "critical": 3}
    top = "ok"
    for item in alerts:
        if severity_rank[item["severity"]] > severity_rank[top]:
            top = item["severity"]

    return {
        "aqi": aqi,
        "co2": co2_info,
        "humidity": rh_info,
        "temperature": temp_info,
        "alerts": alerts,
        "status": top,
        "ventilation": ventilation,
        "filtration": filtration,
    }


def ventilation_recommendation(indoor: dict, outdoor: dict | None = None) -> dict:
    """Decide whether to open windows, keep them closed, or use mechanical ventilation."""
    location = indoor.get("location", "indoor")
    if location == "outdoor":
        aqi = composite_aqi(float(indoor["pm25"]), float(indoor["pm10"]))
        if aqi["aqi"] <= 50:
            return {
                "action": "outdoor_ok",
                "title": "Outdoor air is good",
                "detail": "Outdoor particle levels are in the Good range. Indoor spaces can ventilate if CO2 is rising.",
            }
        if aqi["aqi"] <= 100:
            return {
                "action": "outdoor_moderate",
                "title": "Outdoor air is moderate",
                "detail": "Sensitive people should limit long outdoor exertion. Short window airing is still reasonable.",
            }
        return {
            "action": "keep_closed",
            "title": "Keep windows closed",
            "detail": "Outdoor particle pollution is elevated. Prefer filtered indoor air until levels drop.",
        }

    co2 = float(indoor["co2"])
    indoor_pm = float(indoor["pm25"])
    outdoor_pm = float(outdoor["pm25"]) if outdoor else None
    outdoor_aqi = composite_aqi(float(outdoor["pm25"]), float(outdoor["pm10"]))["aqi"] if outdoor else None

    outdoor_cleaner = outdoor_pm is not None and outdoor_pm + 2 < indoor_pm
    outdoor_good = outdoor_aqi is None or outdoor_aqi <= 100

    if co2 >= 1000 and outdoor_good:
        return {
            "action": "ventilate",
            "title": "Ventilate now",
            "detail": "Indoor CO2 is elevated and outdoor air is acceptable. Open windows for 10–15 minutes or run an HRV/ERV.",
        }
    if co2 >= 1000 and not outdoor_good:
        return {
            "action": "mechanical",
            "title": "Use filtered mechanical ventilation",
            "detail": "CO2 is high but outdoor particles are elevated. Keep windows closed and run a filtered fan, HRV, or air purifier with outdoor intake if available.",
        }
    if indoor_pm > 35.4 and outdoor_cleaner and outdoor_good:
        return {
            "action": "air_out",
            "title": "Air out the room",
            "detail": "Indoor particles are higher than outside. A short window airing can help, then close up and filter.",
        }
    if indoor_pm > 12.0 and outdoor_aqi is not None and outdoor_aqi > 100:
        return {
            "action": "seal_and_filter",
            "title": "Seal and filter",
            "detail": "Keep windows closed. Run a HEPA purifier and avoid indoor sources such as frying, candles, or incense.",
        }
    if co2 < 800 and indoor_pm <= 12.0:
        return {
            "action": "hold",
            "title": "Air is in a healthy range",
            "detail": "CO2 and particles look good. Continue normal ventilation and keep filters clean.",
        }
    return {
        "action": "monitor",
        "title": "Keep monitoring",
        "detail": "Readings are mixed. Recheck after cooking, cleaning, or occupancy changes.",
    }


def filtration_recommendation(indoor: dict, outdoor: dict | None = None) -> dict:
    pm25 = float(indoor["pm25"])
    outdoor_pm = float(outdoor["pm25"]) if outdoor else None
    if pm25 > 35.4 or (outdoor_pm is not None and outdoor_pm > 35.4):
        return {
            "action": "run_hepa",
            "title": "Run HEPA filtration",
            "needed": True,
            "detail": "Particle levels warrant continuous HEPA or MERV-13 filtration. Replace the kit pre-filter if airflow has dropped.",
        }
    if pm25 > 12.0:
        return {
            "action": "filter_watch",
            "title": "Filtration recommended",
            "needed": True,
            "detail": "PM2.5 is above the WHO 24-hour guideline. Run a purifier on a medium setting, especially while sleeping.",
        }
    return {
        "action": "filter_ok",
        "title": "Filters can stay on auto",
        "needed": False,
        "detail": "Particle levels are low. Keep the purifier on auto and inspect the kit pre-filter monthly.",
    }


def _alert(severity: str, kind: str, message: str) -> dict:
    return {"severity": severity, "kind": kind, "message": message}
