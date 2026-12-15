from tastyai.agents.orchestrator.state import (
    ActiveConstraints,
    ChatTurn,
    RecipeCandidate,
    SessionState,
)


def test_session_state_round_trip() -> None:
    state = SessionState(
        messages=[ChatTurn(role="user", content="Hola")],
        user_id="u-1",
        language="Spanish",
        active_constraints=ActiveConstraints(
            query="cena italiana",
            cuisine="Italian",
            diet_tags=["low-carb"],
        ),
        candidates=[
            RecipeCandidate(
                recipe_id="r-1",
                title="Pasta",
                key_facts="Italian, low-carb",
                total_minutes=20,
                carbs_g=12,
                calories_kcal=300,
            ),
            RecipeCandidate(
                recipe_id="r-2",
                title="Soup",
                key_facts="Light",
            ),
        ],
    )
    again = SessionState.model_validate_json(state.model_dump_json())
    assert again == state
    assert again.candidates[0].carbs_g == 12
    assert again.candidates[1].total_minutes is None
    assert again.candidates[1].carbs_g is None
    assert again.candidates[1].calories_kcal is None
    assert again.selected_recipe_id is None
    assert again.recipe_card is None
