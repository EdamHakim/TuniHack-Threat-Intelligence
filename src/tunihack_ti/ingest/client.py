"""Downloads with retry and backoff on connection errors, 429 and 5xx only."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from tunihack_ti.ingest.exceptions import IngestError, NotPublishedError

log = logging.getLogger(__name__)

RETRIES = 5
# statuses meaning "no such file" unless a feed says otherwise
MISSING: frozenset[int] = frozenset({404})
USER_AGENT = "tunihack-ti/0.1 (research prototype)"


def make_client() -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=httpx.Timeout(60.0)
    )


def get_json(client: httpx.Client, url: str) -> object:
    return _send(client, url).json()


def get_text(client: httpx.Client, url: str) -> str:
    return _send(client, url).text


def download_all(
    client: httpx.Client, jobs: dict[Path, str], workers: int, missing: frozenset[int] = MISSING
) -> list[Path]:
    """Download {dest: url} in parallel; files the server says do not exist are logged, skipped."""
    with ThreadPoolExecutor(workers) as pool:
        futures = {
            dest: pool.submit(download, client, url, dest, missing=missing)
            for dest, url in jobs.items()
        }
    paths: list[Path] = []
    for dest, fut in futures.items():
        try:
            paths.append(fut.result())
        except NotPublishedError:
            log.warning("not published, skipped: %s", jobs[dest])
    return paths


def download(
    client: httpx.Client,
    url: str,
    dest: Path,
    sleep: float = 2.0,
    missing: frozenset[int] = MISSING,
) -> Path:
    """Fetch `url` into `dest` unless it is already there. Goes via a temp file, never partial."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(RETRIES):
        try:
            with client.stream("GET", url) as resp:
                if _retryable(resp, attempt, missing):
                    time.sleep(sleep * 2**attempt)
                    continue
                with tmp.open("wb") as f:
                    for chunk in resp.iter_bytes():
                        f.write(chunk)
            tmp.replace(dest)
            return dest
        except httpx.TransportError as e:
            if attempt == RETRIES - 1:
                raise IngestError(f"{url}: {e}") from e
            log.warning("retrying %s after %s", url, e)
            time.sleep(sleep * 2**attempt)
    raise IngestError(f"{url}: still failing after {RETRIES} tries")


def _send(client: httpx.Client, url: str, sleep: float = 2.0) -> httpx.Response:
    for attempt in range(RETRIES):
        try:
            resp = client.get(url)
        except httpx.TransportError as e:
            if attempt == RETRIES - 1:
                raise IngestError(f"{url}: {e}") from e
            time.sleep(sleep * 2**attempt)
            continue
        if not _retryable(resp, attempt, MISSING):
            return resp
        time.sleep(sleep * 2**attempt)
    raise IngestError(f"{url}: still failing after {RETRIES} tries")


def _retryable(resp: httpx.Response, attempt: int, missing: frozenset[int]) -> bool:
    """True when the caller should wait and retry; raises on a final or permanent failure."""
    if resp.status_code in missing:
        raise NotPublishedError(str(resp.url))
    if resp.status_code == 429 or resp.status_code >= 500:
        if attempt == RETRIES - 1:
            raise IngestError(f"{resp.url}: HTTP {resp.status_code}")
        return True
    if resp.is_error:
        raise IngestError(f"{resp.url}: HTTP {resp.status_code}")
    return False
