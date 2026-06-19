"""Recipe business logic (transport-agnostic)."""

from __future__ import annotations

from kitchenos.core.config import get_settings
from kitchenos.core.storage import Repository

from .ai import RecipeAIClient, default_client
from .models import CreateRecipeRequest, Recipe, RecipeMatch

SOURCE = "kitchenos.recipes"


def _repo() -> Repository:
    return Repository(get_settings().recipes_table)


def create_recipe(req: CreateRecipeRequest) -> Recipe:
    recipe = Recipe(**req.model_dump())
    _repo().put(_to_item(recipe))
    return recipe


def get_recipe(recipe_id: str) -> Recipe | None:
    item = _repo().get(_pk(recipe_id))
    return Recipe.model_validate(item) if item else None


def search_recipes(query: str, client: RecipeAIClient | None = None) -> list[RecipeMatch]:
    client = client or default_client()
    recipes = [Recipe.model_validate(item) for item in _repo().scan()]
    return client.rank(query, recipes)


def _pk(recipe_id: str) -> str:
    return f"RECIPE#{recipe_id}"


def _to_item(recipe: Recipe) -> dict:
    item = recipe.model_dump(mode="json")
    item["pk"] = _pk(recipe.recipe_id)
    return item
