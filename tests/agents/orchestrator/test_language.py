from langchain_core.messages import HumanMessage

from tastyai.agents.orchestrator.language import detect_language, lock_language


def test_first_spanish_message_locks_and_later_english_does_not() -> None:
    locked = lock_language(
        None,
        [HumanMessage(content="Quiero una cena italiana baja en carbohidratos")],
        detect=lambda _text: "Spanish",
    )
    assert locked == "Spanish"

    def _forbid(_text: str) -> str:
        raise AssertionError("language must stay locked")

    assert (
        lock_language(
            "Spanish",
            [HumanMessage(content="Now tell me in English")],
            detect=_forbid,
        )
        == "Spanish"
    )


def test_lingua_detects_spanish_and_english() -> None:
    spanish = detect_language(
        "Quiero una cena italiana baja en carbohidratos para esta noche"
    )
    english = detect_language("I want a quick chicken soup for dinner tonight")
    assert spanish == "Spanish"
    assert english == "English"
