"""Smoke semantic and filtered search against the Pinecone recipe index."""

import argparse
import sys

from pinecone import PineconeError

from tastyai.config import load_settings
from tastyai.index.client import PineconeConfigError, open_index
from tastyai.index.search import search_recipes

DEFAULT_QUERY = "low carb italian dinner"
DEFAULT_SPANISH_QUERY = "cena italiana baja en carbohidratos"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run a filtered semantic search and a Spanish query against the "
            "English recipe catalog in Pinecone."
        )
    )
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--max-carbs", type=float, default=20)
    parser.add_argument(
        "--cuisine",
        default="Italian",
        help="Cuisine filter for the main query. Pass an empty string to skip it.",
    )
    parser.add_argument("--spanish-query", default=DEFAULT_SPANISH_QUERY)
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)
    if args.top_k < 1:
        parser.error("--top-k must be a positive integer")

    settings = load_settings()
    try:
        index = open_index(settings)
    except PineconeConfigError as exc:
        print(exc, file=sys.stderr)
        return 1

    cuisine = args.cuisine.strip() or None
    try:
        filtered = search_recipes(
            index,
            args.query,
            max_carbs=args.max_carbs,
            cuisine=cuisine,
            top_k=args.top_k,
        )
        spanish = search_recipes(index, args.spanish_query, top_k=args.top_k)
    except PineconeError as exc:
        print(_safe_error(exc, settings), file=sys.stderr)
        return 1

    _print_hits(
        f"{args.query!r} carbs_g <= {args.max_carbs}"
        + (f" cuisine={cuisine}" if cuisine else ""),
        filtered,
    )
    _print_hits(f"Spanish query {args.spanish_query!r}", spanish)
    return 0


def _print_hits(label: str, hits: list[dict]) -> None:
    print(label)
    if not hits:
        print("  (no hits)")
        return
    for hit in hits:
        fields = hit["fields"]
        title = fields.get("clean_title") or fields.get("title") or hit["id"]
        print(
            f"  {hit['id']}  score={hit['score']}  "
            f"carbs_g={fields.get('carbs_g')}  {title}"
        )


def _safe_error(exc: BaseException, settings: object) -> str:
    message = str(exc)
    key = getattr(settings, "pinecone_api_key", None)
    if key is not None:
        secret = key.get_secret_value()
        if secret:
            message = message.replace(secret, "**********")
    return message


if __name__ == "__main__":
    raise SystemExit(main())
