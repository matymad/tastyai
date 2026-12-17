import json

from evals.dataset import DATASET_PATH, load_cases, select_suite


def test_dataset_schema_offline() -> None:
    lines = DATASET_PATH.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 20
    assert all(line.strip() for line in lines)
    first = json.loads(lines[0])
    assert first["id"] == "es-course"
    assert first["language"] == "Spanish"
    assert first["suite"] == "smoke"
    turns = first["sessions"][0]["turns"]
    assert len(turns) == 5
    text = " ".join(turn["user"] for turn in turns).casefold()
    assert "italian" in text
    assert "carb" in text
    assert turns[1]["expect"]["refinement"] == {"field": "total_minutes", "lower": True}
    assert turns[2]["expect"]["compare_field"] == "total_minutes"
    assert turns[3]["expect"]["compare_field"] == "carbs_g"
    assert turns[4]["expect"]["present"] is True

    cases = load_cases()
    assert len(cases) == 20
    assert cases[0].id == "es-course"
    smoke = select_suite(cases, "smoke")
    assert [case.id for case in smoke] == [
        "es-course",
        "en-find",
        "en-quicker",
        "en-compare",
        "en-offtopic",
    ]
    assert [case.language for case in smoke] == [
        "Spanish",
        "English",
        "English",
        "English",
        "English",
    ]
    assert select_suite(cases, "full") == cases
    image = [case for case in cases if "image" in case.tags]
    assert [case.id for case in image] == ["en-image"]
    assert image[0].suite == "full"
    assert image[0].id not in {case.id for case in smoke}
    assert {"Spanish", "English", "Portuguese", "French", "Italian"} <= {
        case.language for case in cases
    }
    expects = [turn.expect for case in cases for session in case.sessions for turn in session.turns]
    assert any(len(case.sessions) == 2 for case in cases)
    assert any(item.relaxed for item in expects)
    assert any((item.constraints or {}).get("allergies") for item in expects)
    assert any((item.constraints or {}).get("exclude_ingredients") for item in expects)
    assert any("vegetarian" in ((item.constraints or {}).get("diet_tags") or []) for item in expects)
    assert any(item.refinement is not None and item.refinement.field == "carbs_g" for item in expects)
