"""Cached dish image from the OpenRouter Images API."""

import base64
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from tastyai.config import MODEL_REGISTRY, PROJECT_ROOT

IMAGES_URL = "https://openrouter.ai/api/v1/images"
IMAGE_MODEL = str(MODEL_REGISTRY["image"]["model_id"])
DEFAULT_CACHE_DIR = PROJECT_ROOT / "data" / "images"

Poster = Callable[[dict[str, Any]], dict[str, Any]]
CostRecorder = Callable[[float], None]


def generate_image(
    recipe_id: str,
    prompt: str,
    *,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    poster: Poster | None = None,
    record_cost: CostRecorder | None = None,
    api_key: str | None = None,
) -> Path:
    """Return the PNG path. A file already on disk skips the API and records no cost."""
    path = _image_path(cache_dir, recipe_id)
    if path.is_file():
        return path
    payload = {"model": IMAGE_MODEL, "prompt": prompt}
    response = (poster or _live_poster(api_key))(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_image_bytes(response))
    cost = _cost(response)
    if cost is not None and record_cost is not None:
        record_cost(cost)
    return path


def record_image_cost(cost: float, *, recipe_id: str) -> None:
    """Attach the provider cost to the current Langfuse trace."""
    from tastyai.config import load_settings
    from tastyai.tracing import Tracing

    tracing = Tracing(load_settings())
    with tracing.client.start_as_current_observation(
        name="generate-image",
        as_type="generation",
        model=IMAGE_MODEL,
    ) as observation:
        observation.update(
            cost_details={"total": cost},
            metadata={"recipe_id": recipe_id},
        )
    tracing.flush()


def _live_poster(api_key: str | None) -> Poster:
    from tastyai.config import load_settings

    key = api_key
    if key is None:
        key = load_settings().openrouter_api_key.get_secret_value()

    def poster(payload: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            IMAGES_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))

    return poster


def _image_path(cache_dir: Path, recipe_id: str) -> Path:
    name = recipe_id.strip()
    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise ValueError(f"Invalid recipe id for an image path: {recipe_id!r}")
    return cache_dir / f"{name}.png"


def _image_bytes(response: dict[str, Any]) -> bytes:
    data = response.get("data") or []
    if not data or not isinstance(data, list):
        raise ValueError("Image response did not include data")
    encoded = data[0].get("b64_json") or data[0].get("base64")
    if not isinstance(encoded, str) or not encoded.strip():
        raise ValueError("Image response did not include image bytes")
    return base64.b64decode(encoded)


def _cost(response: dict[str, Any]) -> float | None:
    usage = response.get("usage")
    if not isinstance(usage, dict):
        return None
    cost = usage.get("cost")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        return None
    if cost <= 0:
        return None
    return float(cost)
