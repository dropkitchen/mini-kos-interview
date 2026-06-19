"""Run mini-KitchenOS locally with no AWS account.

Starts an in-process HTTP server that routes to the real Lambda API handlers,
backed by a moto-mocked DynamoDB and the in-memory event bus. Cross-service
event flows (session -> device -> telemetry -> session) work end to end.

    poe run-local         # then hit http://localhost:8080

Zero credentials, zero deploy -- the same handler + service + event code that
runs in AWS.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import yaml

# Force local-friendly settings BEFORE importing anything that reads them.
os.environ.setdefault("KITCHENOS_BUS_TRANSPORT", "memory")
os.environ.setdefault("AWS_DEFAULT_REGION", "eu-west-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")

from moto import mock_aws  # noqa: E402

from kitchenos.core.bus import in_memory_bus  # noqa: E402
from kitchenos.core.config import reset_settings  # noqa: E402
from kitchenos.core.events import EventType  # noqa: E402
from kitchenos.core.storage import create_tables_for_local  # noqa: E402
from kitchenos.services.cooking_sessions import handler as sessions_handler  # noqa: E402
from kitchenos.services.cooking_sessions import service as sessions_service  # noqa: E402
from kitchenos.services.device_control import handler as devices_handler  # noqa: E402
from kitchenos.services.device_control import service as devices_service  # noqa: E402
from kitchenos.services.recipes import handler as recipes_handler  # noqa: E402

# (method, path-prefix) -> api handler. Longest prefix wins.
ROUTES = [
    ("/sessions", sessions_handler.api_handler),
    ("/devices", devices_handler.api_handler),
    ("/recipes", recipes_handler.api_handler),
]


class _FakeContext:
    """Minimal stand-in for the AWS Lambda context, enough for powertools."""

    function_name = "local"
    function_version = "$LATEST"
    invoked_function_arn = "arn:aws:lambda:local:0:function:local"
    memory_limit_in_mb = 128
    aws_request_id = "local-request"
    log_group_name = "/aws/lambda/local"
    log_stream_name = "local"

    def get_remaining_time_in_millis(self) -> int:
        return 30000


OPENAPI_ROOT = Path(__file__).resolve().parent.parent / "openapi"


def load_spec_routes() -> list[str]:
    """Read the OpenAPI specs and return their declared routes.

    The same specs drive the real API Gateway (via the SpecRestApi construct);
    loading them here keeps the local contract visible and spec-first.
    """
    routes: list[str] = []
    for spec_file in sorted(OPENAPI_ROOT.glob("*/openapi.yaml")):
        spec = yaml.safe_load(spec_file.read_text())
        for path, methods in spec.get("paths", {}).items():
            for verb in methods:
                if verb.lower() in {"get", "post", "put", "patch", "delete"}:
                    routes.append(f"{verb.upper()} {path}")
    return sorted(routes)


def _wire_event_consumers() -> None:
    """Subscribe consumers to the in-memory bus, mimicking EventBridge rules."""
    bus = in_memory_bus()
    bus.subscribe(EventType.SESSION_STARTED, lambda e: devices_service.on_session_started(e.detail))
    bus.subscribe(
        EventType.DEVICE_TELEMETRY_REPORTED,
        lambda e: sessions_service.on_device_telemetry(e.detail),
    )


def _to_apigw_event(method: str, path: str, query: str, body: str) -> dict:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"content-type": "application/json"},
        "queryStringParameters": _parse_query(query),
        "requestContext": {
            "accountId": "local",
            "apiId": "local",
            "stage": "$default",
            "requestId": "local-request",
            "routeKey": "$default",
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "local-harness",
            },
        },
        "body": body or None,
        "isBase64Encoded": False,
    }


def _parse_query(query: str) -> dict[str, str]:
    params: dict[str, str] = {}
    for pair in query.split("&"):
        if "=" in pair:
            key, value = pair.split("=", 1)
            params[key] = value.replace("+", " ")
    return params


def _dispatch(method: str, raw_path: str, body: str) -> tuple[int, str]:
    parsed = urlparse(raw_path)
    for prefix, handler in ROUTES:
        if parsed.path.startswith(prefix):
            event = _to_apigw_event(method, parsed.path, parsed.query, body)
            result = handler(event, _FakeContext())
            return result.get("statusCode", 200), result.get("body", "")
    return 404, json.dumps({"error": "no route"})


class _Handler(BaseHTTPRequestHandler):
    def _handle(self, method: str) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode() if length else ""
        status, payload = _dispatch(method, self.path, body)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload.encode())

    def do_GET(self) -> None:  # noqa: N802
        self._handle("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._handle("POST")

    def log_message(self, *_args) -> None:  # silence default logging
        return


@mock_aws
def main() -> None:
    reset_settings()
    create_tables_for_local()
    _wire_event_consumers()
    port = int(os.environ.get("PORT", "8080"))
    print(f"mini-KitchenOS listening on http://localhost:{port} (Ctrl+C to stop)", flush=True)
    print("Routes (from openapi/*/openapi.yaml):", flush=True)
    for route in load_spec_routes():
        print(f"  {route}", flush=True)
    print(f"Try:  curl -s localhost:{port}/recipes/search?q=chicken", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), _Handler).serve_forever()


if __name__ == "__main__":
    main()
