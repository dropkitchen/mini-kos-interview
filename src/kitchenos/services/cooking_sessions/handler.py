"""Lambda handlers for cooking-sessions."""

from __future__ import annotations

import json
from typing import Any

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.utilities.typing import LambdaContext

from kitchenos.core.observability import build_observability

from . import service
from .models import StartSessionRequest

logger, tracer, metrics = build_observability("cooking-sessions")
app = APIGatewayHttpResolver()


@app.post("/sessions")
def start() -> dict[str, Any]:
    req = StartSessionRequest.model_validate(app.current_event.json_body)
    return service.start_session(req).model_dump(mode="json")


@app.get("/sessions/<session_id>")
def get(session_id: str) -> dict[str, Any]:
    session = service.get_session(session_id)
    if session is None:
        raise NotFoundError
    return session.model_dump(mode="json")


@app.post("/sessions/<session_id>/advance")
def advance(session_id: str) -> dict[str, Any]:
    return service.advance_step(session_id).model_dump(mode="json")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def api_handler(event: dict, context: LambdaContext) -> dict:
    return app.resolve(event, context)


@logger.inject_lambda_context
def events_handler(event: dict, context: LambdaContext) -> None:
    for record in event.get("Records", []):
        body = json.loads(record["body"])
        detail = body.get("detail", body)
        service.on_device_telemetry(detail)
