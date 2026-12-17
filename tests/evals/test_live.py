import pytest


@pytest.mark.eval
def test_live_smoke_suite() -> None:
    """Live smoke run. CI skips this marker."""
    from evals.run import main

    assert main(["--suite", "smoke"]) == 0
