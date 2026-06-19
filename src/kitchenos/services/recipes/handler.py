"""Lambda handler for the recipes API."""

from __future__ import annotations

from typing import Any

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver
from aws_lambda_powertools.event_handler.exceptions import NotFoundError
from aws_lambda_powertools.utilities.typing import LambdaContext

from kitchenos.core.observability import build_observability

from . import service
from .models import CreateRecipeRequest

logger, tracer, metrics = build_observability("recipes")
app = APIGatewayHttpResolver()


@app.post("/recipes")
def create() -> dict[str, Any]:
    req = CreateRecipeRequest.model_validate(app.current_event.json_body)
    return service.create_recipe(req).model_dump(mode="json")


@app.get("/recipes/<recipe_id>")
def get(recipe_id: str) -> dict[str, Any]:
    recipe = service.get_recipe(recipe_id)
    if recipe is None:
        raise NotFoundError
    return recipe.model_dump(mode="json")


@app.get("/recipes/search")
def search() -> dict[str, Any]:
    query = app.current_event.get_query_string_value("q", default_value="") or ""
    matches = service.search_recipes(query)
    return {"query": query, "matches": [m.model_dump(mode="json") for m in matches]}


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def api_handler(event: dict, context: LambdaContext) -> dict:
    return app.resolve(event, context)
