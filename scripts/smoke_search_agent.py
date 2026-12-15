"""Run the search agent on a hard multi-constraint brief."""

import argparse
import sys

from tastyai.agents.search.agent import run_search
from tastyai.agents.search.brief import HardConstraints, SearchBrief, SoftPreference
from tastyai.config import load_settings

DEFAULT_QUERY = "vegan low-carb Mexican under 20 minutes"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run the recipe search agent on a hard multi-constraint brief "
            "and print the SearchResult. The run is traced in Langfuse "
            "with the tag search-agent."
        )
    )
    parser.add_argument("--query", default=DEFAULT_QUERY)
    args = parser.parse_args(argv)

    settings = load_settings()
    brief = SearchBrief(
        query=args.query,
        hard=HardConstraints(
            cuisine="Mexican",
            diet_tags=["vegan", "low-carb"],
            max_minutes=20,
            max_carbs_g=20,
        ),
        soft=[SoftPreference(name="meal_type", value="dinner")],
        k=3,
    )
    secrets = (
        settings.openrouter_api_key.get_secret_value(),
        settings.langfuse_public_key.get_secret_value(),
        settings.langfuse_secret_key.get_secret_value(),
    )
    try:
        result = run_search(brief, settings=settings)
    except Exception as exc:  # noqa: BLE001
        text = f"{type(exc).__name__}: {exc}"
        for secret in secrets:
            if secret:
                text = text.replace(secret, "**********")
        print(
            f"Search failed against {settings.mcp_server_url}: {text}",
            file=sys.stderr,
        )
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
