"""Domain event envelope and event-type catalogue.

Every cross-service message is wrapped in a small, versioned envelope so
consumers can evolve independently. Detail-types are the routing key used by
EventBridge rules (and by the in-memory bus locally).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class EventType:
    """Catalogue of detail-types published on the KitchenOS bus."""

    SESSION_STARTED = "cooking.session.started"
    SESSION_COMPLETED = "cooking.session.completed"
    DEVICE_REGISTERED = "device.registered"
    DEVICE_COMMAND_SENT = "device.command.sent"
    DEVICE_TELEMETRY_REPORTED = "device.telemetry.reported"


class DomainEvent(BaseModel):
    """A versioned event envelope. `detail` carries the type-specific payload."""

    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    detail_type: str
    source: str
    version: str = "1"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    detail: dict[str, Any]
