from tastyai.data.download import SHARD_NAMES, SHARD_URLS, download_recipenlg


def test_download_writes_expected_shards(tmp_path) -> None:
    calls: list[str] = []

    def fake_download(url: str, dest) -> None:
        calls.append(url)
        dest.write_bytes(b"parquet")

    paths = download_recipenlg(tmp_path, downloader=fake_download)
    assert [path.name for path in paths] == list(SHARD_NAMES)
    assert calls == [SHARD_URLS[name] for name in SHARD_NAMES]
    assert all("Mahimas/recipenlg" in url and name in url for url, name in zip(calls, SHARD_NAMES, strict=True))


def test_download_skips_files_already_present(tmp_path) -> None:
    existing = tmp_path / "0000.parquet"
    existing.write_bytes(b"already")
    calls: list[str] = []

    def fake_download(url: str, dest) -> None:
        calls.append(dest.name)
        dest.write_bytes(b"new")

    download_recipenlg(tmp_path, downloader=fake_download)
    assert "0000.parquet" not in calls
    assert existing.read_bytes() == b"already"
    assert len(calls) == len(SHARD_NAMES) - 1
