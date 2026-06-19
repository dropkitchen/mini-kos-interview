"""Contract tests: the OpenAPI specs are the source of truth, so keep them honest.

These guard the spec <-> code/infra link that the SpecRestApi construct relies on:
every operation must point at a known Lambda logical id, and the specs must stay
in sync with the routes the services actually serve.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

OPENAPI_ROOT = Path(__file__).resolve().parent.parent / "openapi"
KNOWN_LAMBDAS = {"CookingSessionsApiLambda", "DeviceControlApiLambda", "RecipesApiLambda"}

SPEC_FILES = sorted(OPENAPI_ROOT.glob("*/openapi.yaml"))


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def test_specs_exist():
    assert {p.parent.name for p in SPEC_FILES} == {"cooking-session", "device-control", "recipes"}


@pytest.mark.parametrize("spec_file", SPEC_FILES, ids=lambda p: p.parent.name)
def test_every_operation_targets_a_known_lambda(spec_file: Path):
    spec = _load(spec_file)
    assert spec.get("paths"), f"{spec_file} has no paths"
    for path, methods in spec["paths"].items():
        for verb, operation in methods.items():
            integration = operation.get("x-amazon-apigateway-integration")
            assert integration, f"{verb.upper()} {path} missing x-amazon-apigateway-integration"
            uri = integration["uri"]
            assert uri.startswith("x-lambda://"), f"{path}: unexpected integration uri {uri}"
            logical_id = uri.removeprefix("x-lambda://")
            assert logical_id in KNOWN_LAMBDAS, f"{path}: unknown lambda {logical_id}"


def test_cooking_session_spec_matches_served_routes():
    """The cooking-session spec must match what the harness/handler actually serve."""
    from scripts.local_harness import load_spec_routes

    routes = set(load_spec_routes())
    expected = {
        "POST /sessions",
        "GET /sessions/{session_id}",
        "POST /sessions/{session_id}/advance",
    }
    assert expected <= routes
