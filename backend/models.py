"""Pydantic models for telemetry ingestion and API responses."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TelemetryIn(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=64)
    location: Literal["indoor", "outdoor"] = "indoor"
    room: str = Field(default="living-room", max_length=64)
    pm25: float = Field(..., ge=0, le=1000)
    pm10: float = Field(..., ge=0, le=2000)
    co2: float = Field(..., ge=0, le=10000)
    temperature: float = Field(..., ge=-40, le=85)
    humidity: float = Field(..., ge=0, le=100)
    battery: float | None = Field(default=None, ge=0, le=100)
    rssi: int | None = Field(default=None, ge=-120, le=0)
    firmware: str | None = Field(default="sim-0.1.0", max_length=32)
    synthetic: bool = True
    recorded_at: datetime | None = None

    @field_validator("device_id", "room")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    def timestamp(self) -> datetime:
        if self.recorded_at is None:
            return datetime.now(timezone.utc)
        if self.recorded_at.tzinfo is None:
            return self.recorded_at.replace(tzinfo=timezone.utc)
        return self.recorded_at.astimezone(timezone.utc)


class DeviceOut(BaseModel):
    device_id: str
    name: str
    location: str
    room: str
    last_seen: str | None = None
