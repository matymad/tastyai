import json

from tastyai.enrichment.prompt import build_messages
from tastyai.enrichment.schema import DIET_ALLOW_LIST

ADVISORY_PHRASES = (
    "how do i",
    "how can i",
    "you should",
    "i recommend",
    "let me",
    "step by step",
    "automate",
    "30,000",
    "30000",
    "guide",
)


def test_messages_are_json_only_and_contain_one_recipe() -> None:
    title = "UNIQUE_TITLE_XYZ"
    messages = build_messages(
        {
            "title": title,
            "ingredients": ["2 tomatoes", "1 onion"],
            "directions": ["Simmer until soft."],
        }
    )
    assert [message["role"] for message in messages] == ["system", "user"]
    system = messages[0]["content"].casefold()
    user = messages[1]["content"]
    assert "json" in system
    assert "prose" in system
    assert title not in messages[0]["content"]
    assert user.count(title) == 1
    assert user.count("Recipe:\n") == 1

    recipe = json.loads(user.split("Recipe:\n", 1)[1])
    assert recipe == {
        "title": title,
        "ingredients": ["2 tomatoes", "1 onion"],
        "directions": ["Simmer until soft."],
    }
    for tag in DIET_ALLOW_LIST:
        assert tag in user

    combined = "\n".join(message["content"] for message in messages).casefold()
    for phrase in ADVISORY_PHRASES:
        assert phrase not in combined
