import numpy as np
import pandas as pd

from tastyai.data.profile import profile_frame


def test_profile_reports_lengths_sources_and_rejects() -> None:
    rows = [
        {"title": "abc", "ingredients": "a", "directions": "d", "source": "Gathered"},
        {"title": "abcd", "ingredients": "bb", "directions": "dd", "source": "Recipes1M"},
        {"title": "abcde", "ingredients": "ccc", "directions": "ddd", "source": "Gathered"},
        {"title": "abc", "ingredients": "aa", "directions": "dd", "source": "Gathered"},
    ]
    rows.extend(
        {"title": "x", "ingredients": "[]", "directions": "[]", "source": "Gathered"}
        for _ in range(20)
    )
    frame = pd.DataFrame(rows)
    report = profile_frame(frame)

    assert report["row_count"] == len(frame)
    assert report["source_counts"]["Gathered"] > 0
    assert report["source_counts"]["Recipes1M"] > 0
    assert report["duplicate_title_count"] == 2
    assert len(report["reject_examples"]) >= 20
    assert any(example["reason"] == "junk title" for example in report["reject_examples"])

    title_lengths = frame["title"].fillna("").astype(str).str.len().to_numpy()
    title_stats = report["length_stats"]["title"]
    assert title_stats["min"] == float(np.min(title_lengths))
    assert title_stats["max"] == float(np.max(title_lengths))
    assert title_stats["mean"] == float(np.mean(title_lengths))
    assert title_stats["percentiles"]["50"] == float(np.percentile(title_lengths, 50))
    for column in ("ingredients", "directions"):
        assert "percentiles" in report["length_stats"][column]
