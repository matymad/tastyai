import base64

from tastyai.config import MODEL_REGISTRY
from tastyai.presentation.image import IMAGE_MODEL, generate_image


def test_first_call_writes_png_and_second_call_skips_the_client(tmp_path) -> None:
    posts: list[dict] = []

    def poster(payload: dict) -> dict:
        posts.append(payload)
        return {"data": [{"b64_json": base64.b64encode(b"png-bytes").decode()}]}

    first = generate_image("r-1", "A realistic food photo of pasta.", cache_dir=tmp_path, poster=poster)
    second = generate_image("r-1", "A realistic food photo of pasta.", cache_dir=tmp_path, poster=poster)
    assert first == second
    assert first.read_bytes() == b"png-bytes"
    assert len(posts) == 1
    assert posts[0]["model"] == IMAGE_MODEL
    assert posts[0]["model"] == MODEL_REGISTRY["image"]["model_id"]
    assert posts[0]["prompt"] == "A realistic food photo of pasta."


def test_new_image_records_cost_and_cache_hit_records_nothing(tmp_path) -> None:
    costs: list[float] = []

    def poster(_payload: dict) -> dict:
        encoded = base64.b64encode(b"png-bytes").decode()
        return {"data": [{"b64_json": encoded}], "usage": {"cost": 0.02}}

    generate_image(
        "r-2",
        "A realistic food photo of soup.",
        cache_dir=tmp_path,
        poster=poster,
        record_cost=costs.append,
    )
    generate_image(
        "r-2",
        "A realistic food photo of soup.",
        cache_dir=tmp_path,
        poster=poster,
        record_cost=costs.append,
    )
    assert costs == [0.02]
