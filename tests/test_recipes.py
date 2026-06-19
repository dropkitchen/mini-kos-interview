from kitchenos.services.recipes import service
from kitchenos.services.recipes.models import CreateRecipeRequest


def test_create_and_get_recipe():
    created = service.create_recipe(
        CreateRecipeRequest(title="Roast Chicken", summary="Classic Sunday roast", tags=["chicken"])
    )
    fetched = service.get_recipe(created.recipe_id)
    assert fetched is not None
    assert fetched.title == "Roast Chicken"


def test_semantic_search_stub_ranks_by_overlap():
    service.create_recipe(
        CreateRecipeRequest(title="Roast Chicken", summary="roast", tags=["chicken"])
    )
    service.create_recipe(
        CreateRecipeRequest(title="Beef Stew", summary="slow cooked beef", tags=["beef"])
    )
    matches = service.search_recipes("chicken roast")
    assert matches
    assert matches[0].recipe.title == "Roast Chicken"
    assert matches[0].score > 0
