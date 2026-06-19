"""Cooking-session domain models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class SessionStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"


class CookingSession(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    recipe_id: str
    device_id: str
    status: SessionStatus = SessionStatus.ACTIVE
    current_step: int = 0
    last_temperature_c: float | None = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StartSessionRequest(BaseModel):
    recipe_id: str
    device_id: str
