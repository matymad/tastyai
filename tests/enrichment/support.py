import json
from pathlib import Path

from tastyai.enrichment.schema import RecipeEnrichment

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "enrichment.json"


def load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def fixture_json(**overrides: object) -> str:
    payload = load_fixture()
    payload.update(overrides)
    return json.dumps(payload)


def sample_enrichment(**overrides: object) -> RecipeEnrichment:
    return RecipeEnrichment.model_validate(json.loads(fixture_json(**overrides)))
