import httpx
import pytest

from tunihack_ti.ingest.client import download
from tunihack_ti.ingest.exceptions import IngestError, NotPublishedError


class Replay:
    """Mock server answering with the given statuses in order (the last one repeats)."""

    def __init__(self, statuses: list[int]) -> None:
        self.statuses = statuses
        self.calls: list[int] = []

    def __call__(self, _: httpx.Request) -> httpx.Response:
        status = self.statuses[min(len(self.calls), len(self.statuses) - 1)]
        self.calls.append(status)
        return httpx.Response(status, content=b"data")

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


def test_retries_429_and_5xx_then_succeeds(tmp_path):
    server = Replay([429, 503, 200])
    dest = download(server.client(), "https://x/f", tmp_path / "f", sleep=0)
    assert dest.read_bytes() == b"data"
    assert server.calls == [429, 503, 200]


def test_404_is_not_published_and_not_retried(tmp_path):
    server = Replay([404])
    with pytest.raises(NotPublishedError):
        download(server.client(), "https://x/f", tmp_path / "f", sleep=0)
    assert server.calls == [404]
    assert not (tmp_path / "f").exists()


def test_other_4xx_fails_without_retry(tmp_path):
    server = Replay([403])
    with pytest.raises(IngestError):
        download(server.client(), "https://x/f", tmp_path / "f", sleep=0)
    assert server.calls == [403]


def test_feed_can_mark_403_as_not_published(tmp_path):
    server = Replay([403])
    with pytest.raises(NotPublishedError):
        download(server.client(), "https://x/f", tmp_path / "f", sleep=0, missing=frozenset({403}))
    assert server.calls == [403]


def test_existing_file_is_not_downloaded_again(tmp_path):
    (tmp_path / "f").write_bytes(b"old")
    server = Replay([200])
    download(server.client(), "https://x/f", tmp_path / "f", sleep=0)
    assert server.calls == []
