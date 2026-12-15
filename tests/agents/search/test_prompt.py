from tastyai.agents.search.brief import HardConstraints, SearchBrief, SoftPreference
from tastyai.agents.search.prompt import build_system_prompt


def test_prompt_states_search_rules_and_omits_pinecone() -> None:
    brief = SearchBrief(
        query="vegan low-carb Mexican under 20 minutes",
        hard=HardConstraints(
            cuisine="Mexican",
            diet_tags=["vegan", "low-carb"],
            max_minutes=20,
            allergies=["peanut"],
            exclude_ingredients=["cilantro"],
        ),
        soft=[SoftPreference(name="meal_type", value="dinner")],
        exclude_ids=["r-9"],
        k=3,
    )
    prompt = build_system_prompt(brief)
    folded = prompt.casefold()
    assert brief.query in prompt
    for name in ("search_recipes", "get_recipe", "list_facets"):
        assert name in prompt
    assert "rewrite" in folded
    assert "uncertain" in folded
    assert "least important soft preference" in folded
    assert "before any hard constraint" in folded
    assert "never relax allergies, exclude_ids, or exclude_ingredients" in folded
    assert "stop once 3 good options exist" in folded
    assert "rewrite once and relax once" in folded
    assert "do not call another tool" in folded
    assert "relaxed" in folded
    assert "no prior conversation" in folded
    assert "peanut" in prompt
    assert "r-9" in prompt
    assert "cilantro" in prompt
    assert "pinecone" not in folded
