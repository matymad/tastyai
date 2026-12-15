"""Download RecipeNLG, clean it, and write candidates.parquet."""

import argparse
from pathlib import Path

from tastyai.config import PROJECT_ROOT
from tastyai.data.cleanup import DEFAULT_PREFILTER_CAP, prefilter_paths
from tastyai.data.download import download_recipenlg
from tastyai.data.postfilter import add_signals, apply_postfilter
from tastyai.data.profile import profile_paths
from tastyai.data.sample import DEFAULT_SAMPLE_SIZE, sample_candidates


def prepare(limit: int | None = None, root: Path | None = None) -> Path:
    root = root or PROJECT_ROOT
    raw_dir = root / "data" / "raw"
    output = root / "data" / "interim" / "candidates.parquet"

    shards = download_recipenlg(raw_dir)
    print(f"Shards ready under {raw_dir}: {len(shards)}")
    report = profile_paths(shards)
    print(
        f"Profiled {report['row_count']} rows; "
        f"sources={report['source_counts']}; "
        f"duplicate_titles={report['duplicate_title_count']}"
    )

    cap = DEFAULT_PREFILTER_CAP if limit is None else min(DEFAULT_PREFILTER_CAP, limit)
    recipes = prefilter_paths(shards, max_rows=cap)
    print(f"Prefilter kept {len(recipes)} recipes (cap {cap})")

    filtered = add_signals(apply_postfilter(recipes))
    sample_size = DEFAULT_SAMPLE_SIZE if limit is None else min(DEFAULT_SAMPLE_SIZE, limit)
    sampled = sample_candidates(filtered, n=sample_size)
    output.parent.mkdir(parents=True, exist_ok=True)
    sampled.to_parquet(output, index=False)
    print(f"Wrote {len(sampled)} candidates to {output}")
    return output


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Download RecipeNLG, clean it, and write candidates.parquet."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max recipes to keep before sampling. Defaults to a 60,000 prefilter and a 30,000 sample.",
    )
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")
    prepare(limit=args.limit)


if __name__ == "__main__":
    main()
