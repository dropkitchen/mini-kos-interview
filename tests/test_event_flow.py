"""End-to-end event flow across services, over the in-memory bus.

session started -> device put into COOKING -> device reports telemetry
            -> active session for that device picks up the temperature.
"""

from kitchenos.core.bus import in_memory_bus
from kitchenos.core.events import EventType
from kitchenos.services.cooking_sessions import service as sessions
from kitchenos.services.cooking_sessions.models import StartSessionRequest
from kitchenos.services.device_control import service as devices
from kitchenos.services.device_control.models import (
    DeviceState,
    RegisterDeviceRequest,
    TelemetryRequest,
)


def _wire_consumers():
    bus = in_memory_bus()
    bus.subscribe(EventType.SESSION_STARTED, lambda e: devices.on_session_started(e.detail))
    bus.subscribe(
        EventType.DEVICE_TELEMETRY_REPORTED, lambda e: sessions.on_device_telemetry(e.detail)
    )


def test_session_start_drives_device_state_and_telemetry_round_trip():
    _wire_consumers()
    devices.register_device(RegisterDeviceRequest(device_id="oven-1", model="SmartOven"))

    session = sessions.start_session(StartSessionRequest(recipe_id="r1", device_id="oven-1"))

    # Reacting to SESSION_STARTED, device-control should have set state to COOKING.
    assert devices.get_device("oven-1").state == DeviceState.COOKING

    # Device reports telemetry; cooking-sessions should stamp it on the session.
    devices.report_telemetry("oven-1", TelemetryRequest(temperature_c=200.0))
    assert sessions.get_session(session.session_id).last_temperature_c == 200.0
