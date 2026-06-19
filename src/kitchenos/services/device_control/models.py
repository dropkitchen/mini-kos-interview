"""Device-control domain models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class DeviceState(StrEnum):
    IDLE = "idle"
    COOKING = "cooking"
    OFFLINE = "offline"


class Device(BaseModel):
    device_id: str
    model: str
    state: DeviceState = DeviceState.IDLE
    last_temperature_c: float | None = None
    registered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RegisterDeviceRequest(BaseModel):
    device_id: str
    model: str


class TelemetryRequest(BaseModel):
    temperature_c: float
