"""FastAPI ingestion backend and dashboard host for Breathe Kit."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.advisor import advise
from backend.alerts import evaluate_reading
from backend.db import (
    init_db,
    insert_reading,
    latest_pair,
    list_alerts,
    list_devices,
    list_readings,
    reading_count,
)
from backend.models import TelemetryIn
from backend.seed import seed_if_empty

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "dashboard"

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.getenv("BREATHE_SEED", "1") != "0":
        seed_if_empty()
    yield


app = FastAPI(
    title="Breathe Kit API",
    description="Open-architecture air-quality telemetry ingestion, AQI, alerts, and advisor.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "service": "breathe-kit",
        "readings": reading_count(),
        "synthetic_demo": True,
    }


@app.post("/api/telemetry")
def ingest(payload: TelemetryIn) -> dict:
    pair = latest_pair()
    outdoor = pair["outdoor"] if payload.location == "indoor" else None
    reading = payload.model_dump()
    reading["recorded_at"] = payload.timestamp().replace(microsecond=0).isoformat()
    reading["name"] = payload.device_id
    evaluation = evaluate_reading(reading, outdoor)
    reading_id = insert_reading(reading, evaluation)
    return {
        "id": reading_id,
        "stored": True,
        "synthetic": payload.synthetic,
        "aqi": evaluation["aqi"],
        "status": evaluation["status"],
        "alerts": evaluation["alerts"],
        "ventilation": evaluation["ventilation"],
        "filtration": evaluation["filtration"],
    }


@app.get("/api/devices")
def devices() -> dict:
    return {"devices": list_devices()}


@app.get("/api/latest")
def latest() -> dict:
    pair = latest_pair()
    indoor = pair["indoor"]
    outdoor = pair["outdoor"]
    evaluation = None
    if indoor:
        evaluation = evaluate_reading(indoor, outdoor)
    elif outdoor:
        evaluation = evaluate_reading(outdoor, None)
    return {
        "indoor": indoor,
        "outdoor": outdoor,
        "devices": pair["devices"],
        "evaluation": evaluation,
        "synthetic": True,
    }


@app.get("/api/readings")
def readings(
    device_id: str | None = None,
    limit: int = Query(default=120, ge=1, le=1000),
) -> dict:
    return {"readings": list_readings(device_id=device_id, limit=limit), "synthetic": True}


@app.get("/api/alerts")
def alerts(limit: int = Query(default=40, ge=1, le=200)) -> dict:
    return {"alerts": list_alerts(limit=limit)}


@app.get("/api/summary")
def summary() -> dict:
    latest_payload = latest()
    indoor = latest_payload["indoor"]
    outdoor = latest_payload["outdoor"]
    if not indoor and not outdoor:
        raise HTTPException(status_code=404, detail="No readings yet")
    history = list_readings(limit=200)
    indoor_hist = [row for row in history if row["location"] == "indoor"]
    return {
        "latest": latest_payload,
        "trend": [
            {
                "recorded_at": row["recorded_at"],
                "aqi": row["aqi"],
                "pm25": row["pm25"],
                "co2": row["co2"],
                "location": row["location"],
            }
            for row in indoor_hist[-48:]
        ],
        "alerts": list_alerts(limit=12),
        "reading_count": reading_count(),
        "synthetic": True,
        "notice": "Sample synthetic telemetry for demo use. Not a medical device.",
    }


@app.get("/api/advisor")
def advisor(force_offline: bool = False) -> dict:
    pair = latest_pair()
    indoor = pair["indoor"]
    outdoor = pair["outdoor"]
    if not indoor and not outdoor:
        raise HTTPException(status_code=404, detail="No readings yet")
    snapshot_indoor = indoor or outdoor
    evaluation = evaluate_reading(snapshot_indoor, outdoor if indoor else None)
    snapshot = {
        "indoor": indoor,
        "outdoor": outdoor,
        "evaluation": evaluation,
        "synthetic": True,
    }
    result = advise(snapshot, force_offline=force_offline)
    result["synthetic"] = True
    return result


@app.get("/")
def index() -> FileResponse:
    return FileResponse(DASHBOARD / "index.html")


@app.get("/favicon.svg")
@app.get("/favicon.ico")
def favicon() -> FileResponse:
    return FileResponse(DASHBOARD / "favicon.svg")


if DASHBOARD.exists():
    app.mount("/css", StaticFiles(directory=DASHBOARD / "css"), name="css")
    app.mount("/js", StaticFiles(directory=DASHBOARD / "js"), name="js")
    assets = DASHBOARD / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
