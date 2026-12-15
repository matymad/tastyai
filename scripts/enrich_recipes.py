"""Enrich candidate recipes with OpenRouter and write recipes.parquet."""

import argparse
import sys
from pathlib import Path

import pandas as pd

from tastyai.config import PROJECT_ROOT, load_settings
from tastyai.enrichment.catalog import (
    enrich_candidates,
    format_catalog_report,
    write_processed_catalog,
)
from tastyai.enrichment.client import (
    EnrichmentClient,
    EnrichmentRequestError,
    OpenRouterEnrichmentModel,
)


def main(argv: list[str] | None = None, *, root: Path | None = None) -> dict[str, object]:
    parser = argparse.ArgumentParser(
        description=(
            "Enrich candidate recipes with OpenRouter "
            "(default google/gemini-2.5-flash-lite) and write "
            "data/processed/recipes.parquet. "
            "Set ENRICHMENT_TRACING=true to tag the Langfuse session 'enrichment'."
        )
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of new recipes to send to the model.",
    )
    parser.add_argument(
        "--catalog-only",
        action="store_true",
        help="Build recipes.parquet from the enrichment cache without calling the model.",
    )
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")

    root = root or PROJECT_ROOT
    candidates_path = root / "data" / "interim" / "candidates.parquet"
    if not candidates_path.is_file():
        print(f"Missing candidates file: {candidates_path}", file=sys.stderr)
        raise SystemExit(1)

    candidates = pd.read_parquet(candidates_path)
    cache_path = root / "data" / "interim" / "enrichment.jsonl"
    output_path = root / "data" / "processed" / "recipes.parquet"
    if not args.catalog_only:
        settings = load_settings()
        chat = OpenRouterEnrichmentModel(settings)
        try:
            sent = enrich_candidates(
                candidates,
                cache_path,
                EnrichmentClient(chat.complete, cost_usd=lambda: chat.last_cost_usd),
                limit=args.limit,
                model=settings.enrichment_model,
            )
        except EnrichmentRequestError as exc:
            print(exc, file=sys.stderr)
            raise SystemExit(1) from exc
        print(f"Sent {len(sent)} recipes to {settings.enrichment_model}.")

    report = write_processed_catalog(candidates, cache_path, output_path)
    print(format_catalog_report(report))
    return report


if __name__ == "__main__":
    main()
