"""F15 over HTTP: on-demand briefs, saved once grounded, served from disk without an LLM."""

from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from tunihack_ti.api.main import app, get_llm, get_ranker, reset_ranker
from tunihack_ti.assistant import AssistantError, LlmClient
from tunihack_ti.rank import make_ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store
from tunihack_ti.store.schema import CveRecord

D = "2025-03-10"
CVE = "CVE-2025-0001"
GOOD = f"Acme Gateway lets a remote user run code [{CVE}]."


class StubLlm(LlmClient):
    def __init__(self, reply: str | None = GOOD, fail: bool = False) -> None:
        self.reply, self.fail, self.calls = reply, fail, 0

    def complete(self, system: str, user: str) -> str | None:
        self.calls += 1
        if self.fail:
            raise AssistantError("down")
        return self.reply


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    store = Store.open()
    store.replace_cves(
        [
            CveRecord(
                cve_id=CVE,
                first_seen=date(2025, 3, 5),
                date_updated=None,
                assigner="acme",
                vendors=["Acme"],
                products=["Gateway"],
                cwes=[],
                cvss_score=None,
                cvss_version=None,
                description="Acme Gateway lets a remote user run code.",
            )
        ]
    )
    s = get_settings()
    reset_ranker()
    app.dependency_overrides[get_ranker] = lambda: make_ranker(
        store, s.rank.model_copy(update={"likelihood": "epss"}), s.pool_days, s.trends
    )
    assistant = s.assistant.model_copy(update={"briefs_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: s.model_copy(update={"assistant": assistant})
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        reset_ranker()


def post(c: TestClient, story: str = CVE, lang: str = "en"):
    return c.post(f"/stories/{story}/brief", json={"as_of": D, "lang": lang})


def use(llm: LlmClient | None) -> None:
    app.dependency_overrides[get_llm] = lambda: llm


def test_unknown_story_is_404(client):
    use(StubLlm())
    assert post(client, "CVE-2025-9999").status_code == 404


def test_grounded_brief_is_saved_then_served_cached(client):
    llm = StubLlm()
    use(llm)
    first = post(client).json()
    assert first["grounded"] and not first["cached"]
    assert first["sentences"][0]["source"] == "CVE.org"
    second = post(client).json()
    assert second["cached"] and second["sentences"] == first["sentences"] and llm.calls == 1


def test_saved_brief_served_without_llm_key(client):
    use(StubLlm())
    post(client)
    use(None)
    r = post(client)
    assert r.status_code == 200 and r.json()["cached"]


def test_no_key_and_nothing_saved_is_503(client):
    use(None)
    assert post(client).status_code == 503


def test_ungrounded_brief_is_not_saved(client):
    llm = StubLlm("You are vulnerable.")
    use(llm)
    assert post(client).json() == {"sentences": [], "grounded": False, "cached": False}
    post(client)
    assert llm.calls == 2


def test_llm_failure_is_502(client):
    use(StubLlm(fail=True))
    assert post(client).status_code == 502


def test_bad_language_is_422(client):
    use(StubLlm())
    assert post(client, lang="de").status_code == 422
