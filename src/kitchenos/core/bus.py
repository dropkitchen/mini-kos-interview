"""Event bus abstraction.

Two transports implement the same interface:

* ``EventBridgeTransport`` -> real AWS, via ``events:PutEvents``.
* ``InMemoryTransport``    -> local harness and tests, dispatches synchronously
  to registered consumer callbacks (simulating EventBridge + SQS fan-out).

Which one is used is decided by ``KITCHENOS_BUS_TRANSPORT``.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable

import boto3

from kitchenos.core.config import get_settings
from kitchenos.core.events import DomainEvent

Consumer = Callable[[DomainEvent], None]


class InMemoryTransport:
    """Synchronous in-process pub/sub keyed by detail-type."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Consumer]] = defaultdict(list)

    def subscribe(self, detail_type: str, consumer: Consumer) -> None:
        self._subscribers[detail_type].append(consumer)

    def publish(self, event: DomainEvent) -> None:
        for consumer in self._subscribers.get(event.detail_type, []):
            consumer(event)


class EventBridgeTransport:
    """Publishes to a real EventBridge bus."""

    def __init__(self) -> None:
        settings = get_settings()
        self._bus_name = settings.event_bus_name
        self._client = boto3.client("events", region_name=settings.aws_region)

    def publish(self, event: DomainEvent) -> None:
        self._client.put_events(
            Entries=[
                {
                    "EventBusName": self._bus_name,
                    "Source": event.source,
                    "DetailType": event.detail_type,
                    "Detail": json.dumps(event.detail),
                }
            ]
        )


# Module-level singletons. The in-memory transport is shared so that the local
# harness and tests can register consumers and observe cross-service flows.
_in_memory = InMemoryTransport()
_eventbridge: EventBridgeTransport | None = None


def get_bus() -> InMemoryTransport | EventBridgeTransport:
    settings = get_settings()
    if settings.bus_transport == "memory":
        return _in_memory
    global _eventbridge
    if _eventbridge is None:
        _eventbridge = EventBridgeTransport()
    return _eventbridge


def in_memory_bus() -> InMemoryTransport:
    """Direct access to the in-memory bus (for harness/test wiring)."""
    return _in_memory


def publish_event(source: str, detail_type: str, detail: dict) -> DomainEvent:
    """Build an envelope and publish it on the configured transport."""
    event = DomainEvent(source=source, detail_type=detail_type, detail=detail)
    get_bus().publish(event)
    return event
