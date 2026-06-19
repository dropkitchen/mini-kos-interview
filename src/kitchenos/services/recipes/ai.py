"""Recipe AI integration boundary.

In production this calls Google Generative AI to embed recipes and run semantic
search / recipe understanding. Here we ship a deterministic local
stub behind the same interface, so nothing external is required to run. The
``RecipeAIClient`` protocol is the seam to plug in a real provider.
"""

from __future__ import annotations

from typing import Protocol

from .models import Recipe, RecipeMatch


class RecipeAIClient(Protocol):
    def rank(self, query: str, recipes: list[Recipe]) -> list[RecipeMatch]: ...


class KeywordSearchClient:
    """A trivial, dependency-free stand-in for semantic search.

    Scores recipes by token overlap between the query and the recipe's
    title/summary/tags. Good enough to demo the flow; intentionally naive so
    there is something real to improve.
    """

    def rank(self, query: str, recipes: list[Recipe]) -> list[RecipeMatch]:
        query_tokens = _tokenize(query)
        matches: list[RecipeMatch] = []
        for recipe in recipes:
            haystack = _tokenize(f"{recipe.title} {recipe.summary} {' '.join(recipe.tags)}")
            overlap = query_tokens & haystack
            score = len(overlap) / len(query_tokens) if query_tokens else 0.0
            if score > 0:
                matches.append(RecipeMatch(recipe=recipe, score=round(score, 3)))
        return sorted(matches, key=lambda m: m.score, reverse=True)


def _tokenize(text: str) -> set[str]:
    return {token for token in text.lower().replace(",", " ").split() if token}


def default_client() -> RecipeAIClient:
    return KeywordSearchClient()
