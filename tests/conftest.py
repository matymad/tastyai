import pytest

from tastyai.config import Settings
from tests.support import ENV_KEYS, TEST_VALUES


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for key in (*ENV_KEYS, "MODEL_SEARCH"):
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in TEST_VALUES.items()) + "\n",
        encoding="utf-8",
    )
    return Settings(_env_file=env_file)
