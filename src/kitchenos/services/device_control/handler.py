"""Lambda handlers for device-control.

* ``api_handler``   -> behind an API Gateway HTTP API.
* ``events_handler``-> triggered by SQS messages fed from EventBridge rules.
"""

from __future__ import annotations

import json
from typing import Any

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver
from aws_lambda_powertools.utilities.typing import LambdaContext

from kitchenos.core.observability import build_observability

from . import service
from .models import RegisterDeviceRequest, TelemetryRequest

logger, tracer, metrics = build_observability("device-control")
app = APIGatewayHttpResolver()


@app.post("/devices")
def register() -> dict[str, Any]:
    req = RegisterDeviceRequest.model_validate(app.current_event.json_body)
    return service.register_device(req).model_dump(mode="json")


@app.get("/devices/<device_id>")
def get(device_id: str) -> dict[str, Any]:
    device = service.get_device(device_id)
    if device is None:
        return {"error": "not found"}
    return device.model_dump(mode="json")


@app.post("/devices/<device_id>/telemetry")
def telemetry(device_id: str) -> dict[str, Any]:
    req = TelemetryRequest.model_validate(app.current_event.json_body)
    return service.report_telemetry(device_id, req).model_dump(mode="json")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def api_handler(event: dict, context: LambdaContext) -> dict:
    return app.resolve(event, context)


@logger.inject_lambda_context
def events_handler(event: dict, context: LambdaContext) -> None:
    """Consume SQS records carrying EventBridge events."""
    for record in event.get("Records", []):
        body = json.loads(record["body"])
        detail = body.get("detail", body)
        service.on_session_started(detail)
