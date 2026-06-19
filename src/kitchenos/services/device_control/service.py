"""Device-control business logic (transport-agnostic).

The Lambda handler and the local harness both call into this layer, so the
behaviour is identical however the code is invoked.
"""

from __future__ import annotations

from kitchenos.core.bus import publish_event
from kitchenos.core.config import get_settings
from kitchenos.core.events import EventType
from kitchenos.core.storage import Repository

from .models import Device, DeviceState, RegisterDeviceRequest, TelemetryRequest

SOURCE = "kitchenos.device-control"


def _repo() -> Repository:
    return Repository(get_settings().devices_table)


def register_device(req: RegisterDeviceRequest) -> Device:
    device = Device(device_id=req.device_id, model=req.model)
    _repo().put(_to_item(device))
    publish_event(SOURCE, EventType.DEVICE_REGISTERED, {"device_id": device.device_id})
    return device


def get_device(device_id: str) -> Device | None:
    item = _repo().get(_pk(device_id))
    return Device.model_validate(item) if item else None


def report_telemetry(device_id: str, req: TelemetryRequest) -> Device:
    device = get_device(device_id)
    if device is None:
        raise KeyError(f"unknown device {device_id}")
    device.last_temperature_c = req.temperature_c
    _repo().put(_to_item(device))
    publish_event(
        SOURCE,
        EventType.DEVICE_TELEMETRY_REPORTED,
        {"device_id": device_id, "temperature_c": req.temperature_c},
    )
    return device


def on_session_started(detail: dict) -> None:
    """Event consumer: when a cooking session starts, put its device into COOKING."""
    device_id = detail.get("device_id")
    if not device_id:
        return
    device = get_device(device_id)
    if device is None:
        return
    device.state = DeviceState.COOKING
    _repo().put(_to_item(device))
    publish_event(
        SOURCE,
        EventType.DEVICE_COMMAND_SENT,
        {"device_id": device_id, "command": "preheat"},
    )


def _pk(device_id: str) -> str:
    return f"DEVICE#{device_id}"


def _to_item(device: Device) -> dict:
    item = device.model_dump(mode="json")
    item["pk"] = _pk(device.device_id)
    return item
