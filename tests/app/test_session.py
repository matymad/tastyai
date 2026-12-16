from app.session import (
    card_view,
    langfuse_session_url,
    next_conversation,
    sidebar_facts,
)


def test_new_conversation_keeps_the_user_and_changes_the_thread() -> None:
    first = next_conversation("demo")
    second = next_conversation(first["user_id"])
    assert second["user_id"] == "demo"
    assert second["thread_id"] != first["thread_id"]


def test_sidebar_shows_language_and_constraints() -> None:
    facts = sidebar_facts(
        {
            "language": "Spanish",
            "active_constraints": {
                "cuisine": "Italian",
                "diet_tags": ["low-carb"],
                "query": "",
                "shown_ids": ["r-1"],
            },
        }
    )
    assert facts["language"] == "Spanish"
    assert facts["constraints"]["cuisine"] == "Italian"
    assert facts["constraints"]["diet_tags"] == ["low-carb"]
    assert "shown_ids" not in facts["constraints"]
    assert "query" not in facts["constraints"]


def test_empty_state_has_no_language_or_constraints() -> None:
    facts = sidebar_facts({})
    assert facts["language"] == ""
    assert facts["constraints"] == {}
    assert sidebar_facts(None) == facts


def test_langfuse_url_uses_the_base_and_thread() -> None:
    url = langfuse_session_url("https://us.cloud.langfuse.com/", "thread-1")
    assert url == "https://us.cloud.langfuse.com/sessions/thread-1"
    assert langfuse_session_url("  ", "thread-1") is None
    assert langfuse_session_url(None, "thread-1") is None


def test_card_view_includes_an_existing_image_only(tmp_path) -> None:
    image = tmp_path / "r-1.png"
    image.write_bytes(b"png")
    shown = card_view(
        {"recipe_card": {"markdown": "# Pasta\n", "image_path": str(image)}}
    )
    assert shown["markdown"] == "# Pasta\n"
    assert shown["image_path"] == str(image)
    missing = card_view(
        {
            "recipe_card": {
                "markdown": "# Pasta\n",
                "image_path": str(tmp_path / "missing.png"),
            }
        }
    )
    assert missing["markdown"] == "# Pasta\n"
    assert missing["image_path"] is None
