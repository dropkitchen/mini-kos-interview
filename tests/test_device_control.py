import pytest

from kitchenos.services.device_control import service
from kitchenos.services.device_control.models import (
    DeviceState,
    RegisterDeviceRequest,
    TelemetryRequest,
)


def test_register_and_get_device():
    service.register_device(RegisterDeviceRequest(device_id="oven-1", model="SmartOven"))
    device = service.get_device("oven-1")
    assert device is not None
    assert device.state == DeviceState.IDLE


def test_telemetry_updates_temperature():
    service.register_device(RegisterDeviceRequest(device_id="oven-1", model="SmartOven"))
    device = service.report_telemetry("oven-1", TelemetryRequest(temperature_c=180.0))
    assert device.last_temperature_c == 180.0


def test_telemetry_for_unknown_device_raises():
    with pytest.raises(KeyError):
        service.report_telemetry("ghost", TelemetryRequest(temperature_c=1.0))
