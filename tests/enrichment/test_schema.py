import json

import pytest
from pydantic import ValidationError

from tastyai.enrichment.schema import RecipeEnrichment, parse_enrichment
from tests.enrichment.support import FIXTURE_PATH, load_fixture


def test_fixture_json_round_trips() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    parsed = RecipeEnrichment.model_validate(payload)
    again = RecipeEnrichment.model_validate_json(parsed.model_dump_json())
    assert again == parsed
    assert again.clean_title == "Tomato Soup"
    assert again.nutrition_provenance is None


def test_nutrition_fields_may_be_null() -> None:
    payload = load_fixture()
    for key in ("calories_kcal", "protein_g", "carbs_g", "fat_g"):
        payload[key] = None
    parsed = RecipeEnrichment.model_validate(payload)
    assert parsed.calories_kcal is None
    assert parsed.protein_g is None
    assert parsed.carbs_g is None
    assert parsed.fat_g is None


def test_confidence_must_be_between_zero_and_one() -> None:
    RecipeEnrichment.model_validate(load_fixture() | {"confidence": 0})
    RecipeEnrichment.model_validate(load_fixture() | {"confidence": 1})
    with pytest.raises(ValidationError):
        RecipeEnrichment.model_validate(load_fixture() | {"confidence": 1.2})


def test_parse_rejects_prose_and_markdown_fences() -> None:
    payload = json.dumps(load_fixture())
    assert parse_enrichment(payload).clean_title == "Tomato Soup"
    with pytest.raises(ValueError):
        parse_enrichment("This is a lovely soup you can make tonight.")
    with pytest.raises((ValueError, TypeError)):
        parse_enrichment(f"```json\n{payload}\n```")
