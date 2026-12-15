import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

SHARD_NAMES: tuple[str, ...] = tuple(f"{index:04d}.parquet" for index in range(5))
_SHARD_BASE = (
    "https://huggingface.co/datasets/Mahimas/recipenlg/resolve/"
    "refs%2Fconvert%2Fparquet/default/train"
)
SHARD_URLS: dict[str, str] = {name: f"{_SHARD_BASE}/{name}" for name in SHARD_NAMES}


def download_recipenlg(
    dest: Path,
    downloader: Callable[[str, Path], None] | None = None,
) -> list[Path]:
    """Download RecipeNLG parquet shards, skipping files that are already present."""
    dest.mkdir(parents=True, exist_ok=True)
    fetch = downloader or _download_file
    written: list[Path] = []
    for name in SHARD_NAMES:
        target = dest / name
        if target.exists() and target.stat().st_size > 0:
            written.append(target)
            continue
        fetch(SHARD_URLS[name], target)
        written.append(target)
    return written


def _download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_name(dest.name + ".partial")
    request = urllib.request.Request(url, headers={"User-Agent": "tastyai-dataset-prep"})
    try:
        with urllib.request.urlopen(request) as response, temporary.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        temporary.replace(dest)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
