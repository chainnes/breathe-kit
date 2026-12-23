"""Air-quality advisor with optional LLM and a deterministic offline fallback."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from backend.alerts import evaluate_reading

SYSTEM_PROMPT = (
    "You are the Breathe Kit air-quality advisor. Reply in clear English. "
    "Give practical home and community health guidance based on the sensor snapshot. "
    "Do not invent readings. Keep the answer under 180 words. "
    "Cover: overall air quality, ventilation, filtration, and one next step."
)


def offline_advice(snapshot: dict) -> dict:
    """Deterministic advisor used when no LLM key is configured or the API fails."""
    indoor = snapshot.get("indoor") or {}
    outdoor = snapshot.get("outdoor") or {}
    evaluation = snapshot.get("evaluation") or evaluate_reading(indoor, outdoor or None)

    aqi = evaluation["aqi"]
    ventilation = evaluation["ventilation"]
    filtration = evaluation["filtration"]
    alerts = evaluation.get("alerts") or []

    indoor_pm = float(indoor.get("pm25", 0))
    indoor_co2 = float(indoor.get("co2", 0))
    outdoor_pm = float(outdoor.get("pm25", 0)) if outdoor else None

    headline = f"Indoor air is {aqi['label'].lower()} (AQI {aqi['aqi']})."
    if aqi["aqi"] <= 50 and indoor_co2 < 800:
        summary = (
            f"{headline} Particles and CO2 are in a healthy range. "
            "Keep daily habits steady: ventilate after cooking and keep filters clean."
        )
    elif aqi["aqi"] <= 100:
        summary = (
            f"{headline} Most people can continue normal activity. "
            "Sensitive groups may notice irritation if they stay in the room for long periods."
        )
    else:
        summary = (
            f"{headline} Reduce indoor sources, run filtration, and follow the ventilation advice below."
        )

    steps = [
        ventilation["detail"],
        filtration["detail"],
    ]
    if indoor_co2 >= 1000:
        steps.append("If people are in the room, prioritize fresh-air exchange even if you only crack a window briefly.")
    if outdoor_pm is not None and outdoor_pm > indoor_pm + 5:
        steps.append("Outdoor particles are higher than indoor air, so keep windows closed after a short check.")
    if alerts:
        steps.append(f"Active alert: {alerts[0]['message']}")

    next_step = ventilation["title"]
    if filtration["needed"] and ventilation["action"] in {"hold", "monitor"}:
        next_step = filtration["title"]

    text = " ".join([summary, *steps[:3]])
    return {
        "source": "offline",
        "headline": headline,
        "summary": summary,
        "advice": text,
        "next_step": next_step,
        "ventilation": ventilation,
        "filtration": filtration,
        "aqi": aqi,
    }


def _llm_configured() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))


def _call_llm(snapshot: dict) -> dict:
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Sensor snapshot JSON:\n" + json.dumps(snapshot, default=str),
            },
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=12.0) as client:
        response = client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
    content = data["choices"][0]["message"]["content"].strip()
    fallback = offline_advice(snapshot)
    return {
        "source": "llm",
        "headline": fallback["headline"],
        "summary": content,
        "advice": content,
        "next_step": fallback["next_step"],
        "ventilation": fallback["ventilation"],
        "filtration": fallback["filtration"],
        "aqi": fallback["aqi"],
        "model": model,
    }


def advise(snapshot: dict, force_offline: bool = False) -> dict[str, Any]:
    """Return advisor output. Falls back offline if the LLM is missing or errors."""
    if force_offline or not _llm_configured():
        result = offline_advice(snapshot)
        result["fallback_reason"] = "no_api_key" if not _llm_configured() else "forced_offline"
        return result
    try:
        return _call_llm(snapshot)
    except Exception as exc:  # noqa: BLE001 — advisor must stay available offline
        result = offline_advice(snapshot)
        result["fallback_reason"] = f"llm_error:{exc.__class__.__name__}"
        return result
