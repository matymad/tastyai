import asyncio
from pathlib import Path

from langchain_core.messages import AIMessage

from evals.dataset import Case, Session, Turn
from evals.transcript import play_case


def test_catalog_fields_and_memory_threads(tmp_path: Path) -> None:
    calls: list[dict] = []

    async def run_turn(message, *, session_id, user_id, state_dir, present, **kwargs):
        calls.append(
            {
                "session_id": session_id,
                "user_id": user_id,
                "state_dir": state_dir,
                "images": present.images_enabled,
                "trace_session_id": kwargs.get("trace_session_id"),
                "trace_tags": kwargs.get("trace_tags"),
            }
        )
        return {
            "messages": [AIMessage(content=f"Reply to {message}")],
            "active_constraints": {},
            "candidates": [
                {
                    "recipe_id": "r-1",
                    "title": "Pasta",
                    "key_facts": "tomato",
                    "total_minutes": 20,
                    "carbs_g": 30,
                    "calories_kcal": 400,
                }
            ],
            "recipe_card": None,
            "profile": {"allergies": ["peanut"]},
        }

    async def read_recipe(recipe_id: str) -> dict:
        assert recipe_id == "r-1"
        return {
            "cuisine": "Italian",
            "diet_tags": ["vegetarian"],
            "ingredients": ["tomato", "pasta"],
            "notes": "not copied",
        }

    case = Case(
        id="en-memory",
        language="English",
        suite="full",
        tags=["memory"],
        sessions=[
            Session(turns=[Turn(user="I am allergic to peanuts.")]),
            Session(turns=[Turn(user="Suggest a snack.")]),
        ],
    )
    transcript = asyncio.run(
        play_case(
            case,
            state_dir=tmp_path,
            user_id="eval-en-memory",
            session_id="eval-sha-en-memory",
            read_recipe=read_recipe,
            run_turn=run_turn,
        )
    )
    assert [call["session_id"] for call in calls] == [
        "eval-sha-en-memory",
        "eval-sha-en-memory-thread-2",
    ]
    assert {call["user_id"] for call in calls} == {"eval-en-memory"}
    assert {call["state_dir"] for call in calls} == {tmp_path}
    assert all(call["images"] is False for call in calls)
    assert calls[0]["trace_session_id"] == "eval-sha-en-memory"
    assert calls[0]["trace_tags"] == ["eval"]
    assert transcript.turns[0].catalog["r-1"] == {
        "cuisine": "Italian",
        "diet_tags": ["vegetarian"],
        "ingredients": ["tomato", "pasta"],
    }
    assert transcript.profile == {"allergies": ["peanut"]}
    assert transcript.error is None


def test_image_tag_enables_presentation_images(tmp_path: Path) -> None:
    seen: dict[str, bool] = {}

    async def run_turn(_message, *, present, **_kwargs):
        seen["images"] = present.images_enabled
        return {"messages": [AIMessage(content="Presented.")], "candidates": [], "profile": {}}

    case = Case(
        id="en-image",
        language="English",
        suite="full",
        tags=["image"],
        sessions=[Session(turns=[Turn(user="Present the first one.")])],
    )
    asyncio.run(
        play_case(
            case,
            state_dir=tmp_path,
            user_id="eval-en-image",
            session_id="eval-sha-en-image",
            read_recipe=lambda _recipe_id: {},
            run_turn=run_turn,
        )
    )
    assert seen["images"] is True
