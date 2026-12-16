from tastyai.agents.orchestrator.prompt import build_system_prompt
from tastyai.agents.orchestrator.state import ActiveConstraints, RecipeCandidate


def test_prompt_locks_spanish_and_omits_pinecone() -> None:
    prompt = build_system_prompt(
        {
            "language": "Spanish",
            "active_constraints": ActiveConstraints(
                query="cena italiana",
                cuisine="Italian",
            ).model_dump(),
            "candidates": [
                RecipeCandidate(
                    recipe_id="r-1",
                    title="Pasta",
                    key_facts="Italian",
                    total_minutes=20,
                    carbs_g=12,
                ).model_dump()
            ],
        }
    )
    folded = prompt.casefold()
    assert "reply only in spanish" in folded
    assert "find_recipes" in folded
    assert "compare_recipes" in folded
    assert "do not call find_recipes" in folded
    assert "keep 2 or 3 options" in folded
    assert "redirect" in folded
    assert "do not invent catalog results" in folded
    assert "present_recipe" in folded
    assert "recipe_card is unused" not in folded
    assert "r-1" in prompt
    assert "pinecone" not in folded
