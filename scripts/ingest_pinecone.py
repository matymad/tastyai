"""Upsert data/processed/recipes.parquet into the Pinecone recipe index."""

import argparse
import sys
from pathlib import Path

import pandas as pd
from pinecone import PineconeError

from tastyai.config import PROJECT_ROOT, load_settings
from tastyai.index.client import PineconeConfigError, index_name, open_index
from tastyai.index.ingest import ingest_frame


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Upsert data/processed/recipes.parquet into Pinecone index "
            "tastyai-recipes. Documents are upserted by recipe_id."
        )
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of catalog rows to upsert.",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Catalog parquet path. Defaults to data/processed/recipes.parquet.",
    )
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")

    settings = load_settings()
    try:
        index = open_index(settings)
    except PineconeConfigError as exc:
        print(exc, file=sys.stderr)
        return 1

    catalog = args.catalog or (PROJECT_ROOT / "data" / "processed" / "recipes.parquet")
    if not catalog.is_file():
        print(f"Missing catalog file: {catalog}", file=sys.stderr)
        return 1

    frame = pd.read_parquet(catalog)
    try:
        count = ingest_frame(index, frame, limit=args.limit)
    except PineconeError as exc:
        print(_safe_error(exc, settings), file=sys.stderr)
        return 1
    print(f"Upserted {count} documents into {index_name(settings)}.")
    return 0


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
