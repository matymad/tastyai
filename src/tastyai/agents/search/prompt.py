"""System prompt for one stateless search brief."""

from tastyai.agents.search.brief import SearchBrief

CATALOG_TOOL_NAMES = ("search_recipes", "get_recipe", "list_facets")


def build_system_prompt(brief: SearchBrief) -> str:
    """Policy plus the brief. The brief is the whole task."""
    tools = ", ".join(CATALOG_TOOL_NAMES)
    never = (
        f"allergies={brief.hard.allergies}, "
        f"exclude_ids={brief.exclude_ids}, "
        f"exclude_ingredients={brief.hard.exclude_ingredients}"
    )
    return "\n".join(
        (
            "You are a stateless recipe search agent.",
            "This brief is the whole task. There is no prior conversation.",
            f"Call only these MCP catalog tools: {tools}.",
            (
                "When the first search_recipes result is empty or irrelevant, "
                "rewrite the semantic query and/or filters before you relax anything."
            ),
            "Call list_facets when a filter value is uncertain.",
            (
                "Then relax the least important soft preference before any hard "
                "constraint. Soft preferences below are listed least important first."
            ),
            f"Never relax allergies, exclude_ids, or exclude_ingredients ({never}).",
            (
                f"Stop once {brief.k} good options exist. Do not keep searching."
            ),
            (
                "You may rewrite once and relax once. After that single "
                "relaxation search, return the result immediately."
            ),
            (
                "Call get_recipe only for a candidate you will return, "
                f"at most once each, and at most {brief.k} times."
            ),
            (
                "If the catalog still falls short, return fewer candidates. "
                "Do not call another tool."
            ),
            (
                "Record every relaxation in the relaxed notes. "
                "Leave relaxed empty when nothing was loosened."
            ),
            (
                "Return 2 or 3 candidates when the catalog can satisfy the brief. "
                "Fewer is allowed only when it still cannot after those relaxations."
            ),
            "",
            _soft_lines(brief),
            "Brief:",
            brief.model_dump_json(indent=2),
        )
    )


def _soft_lines(brief: SearchBrief) -> str:
    if not brief.soft:
        return "Soft preferences: none."
    lines = ["Soft preferences, least important first:"]
    for index, preference in enumerate(brief.soft, start=1):
        lines.append(f"{index}. {preference.name}: {preference.value}")
    return "\n".join(lines)
