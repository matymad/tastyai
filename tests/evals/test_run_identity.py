import subprocess
import sys

from evals.run import experiment_identity


def test_run_name_and_eval_ids_from_a_fake_sha() -> None:
    registry = {
        "orchestrator": {"model_id": "openai/gpt-4o-mini", "temperature": 0.3},
        "search": {"model_id": "google/gemini-2.5-flash-lite", "temperature": 0.0},
        "judge": {"model_id": "google/gemini-3.1-flash-lite", "temperature": 0.0},
        "image": {"model_id": "google/gemini-3.1-flash-lite-image"},
    }
    identity = experiment_identity("abc1234deadbeef", "smoke", registry, "es-course")
    assert identity.run_name == (
        "abc1234-smoke-openai/gpt-4o-mini-google/gemini-2.5-flash-lite"
    )
    assert identity.user_id == "eval-es-course"
    assert identity.session_id == "eval-abc1234deadbeef-es-course"
    assert identity.tag == "eval"
    assert identity.metadata == registry


def test_help_exits_without_a_model_call() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "evals.run", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "--suite" in completed.stdout
    assert "model" not in completed.stderr.casefold()
