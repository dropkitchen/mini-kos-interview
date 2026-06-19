"""Recipe domain models."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class Recipe(BaseModel):
    recipe_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    summary: str
    steps: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class CreateRecipeRequest(BaseModel):
    title: str
    summary: str
    steps: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class RecipeMatch(BaseModel):
    recipe: Recipe
    score: float
