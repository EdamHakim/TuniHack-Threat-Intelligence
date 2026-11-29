"""F10 over HTTP: /ask with a fake LLM, never the real API."""

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from tunihack_ti.api.main import app, get_llm, reset_llm
from tunihack_ti.assistant import AssistantError, LiteLlmClient, LlmClient
from tunihack_ti.settings import get_settings

D = "2025-03-10"


class StubLlm(LlmClient):
    def __init__(self, reply: str | None = "UNKNOWN", fail: bool = False) -> None:
        self.reply, self.fail = reply, fail
        self.user = ""

    def complete(self, system: str, user: str) -> str | None:
        if self.fail:
            raise AssistantError("down")
        self.user = user
        return self.reply


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.pop(get_llm, None)


def test_empty_list_gives_ungrounded_answer(client):
    app.dependency_overrides[get_llm] = lambda: StubLlm("Patch [CVE-2025-0001].")
    r = client.post("/ask", json={"question": "q", "profile": None, "as_of": D})
    assert r.status_code == 200
    # the empty test store ranks nothing, so any citation is outside the list
    assert r.json() == {"answer": "", "story_ids": [], "grounded": False}


def test_profile_question_gets_that_profiles_list(client):
    llm = StubLlm()
    app.dependency_overrides[get_llm] = lambda: llm
    body = {"question": "q", "profile": "ai-startup", "as_of": D}
    assert client.post("/ask", json=body).status_code == 200
    # point in time: the model sees the list for exactly this profile and day
    assert '"profile":"ai-startup"' in llm.user and f'"as_of":"{D}"' in llm.user


def test_llm_failure_is_502(client):
    app.dependency_overrides[get_llm] = lambda: StubLlm(fail=True)
    r = client.post("/ask", json={"question": "q", "profile": None, "as_of": D})
    assert r.status_code == 502


def test_question_length_is_bounded(client):
    app.dependency_overrides[get_llm] = lambda: StubLlm()
    for q in ("", "x" * 501):
        r = client.post("/ask", json={"question": q, "profile": None, "as_of": D})
        assert r.status_code == 422


def test_key_builds_a_litellm_client():
    s = get_settings().model_copy(update={"llm_api_key": SecretStr("test-key")})
    reset_llm()
    try:
        assert isinstance(get_llm(s), LiteLlmClient)
    finally:
        reset_llm()


def test_status_follows_the_key(client):
    for key, enabled in ((None, False), (SecretStr("k"), True)):
        s = get_settings().model_copy(update={"llm_api_key": key})
        app.dependency_overrides[get_settings] = lambda s=s: s
        try:
            assert client.get("/ask/status").json() == {"enabled": enabled}
        finally:
            app.dependency_overrides.pop(get_settings)


def ask_with_evidence_dir(client, out_dir) -> StubLlm:
    s = get_settings()
    evaluate = s.evaluate.model_copy(update={"out_dir": out_dir})
    app.dependency_overrides[get_settings] = lambda: s.model_copy(update={"evaluate": evaluate})
    llm = StubLlm()
    app.dependency_overrides[get_llm] = lambda: llm
    try:
        body = {"question": "How often are you right?", "profile": None, "as_of": "2025-08-01"}
        assert client.post("/ask", json=body).status_code == 200
    finally:
        app.dependency_overrides.pop(get_settings)
    return llm


def test_prompt_includes_evidence_cut_at_as_of(client, tmp_path, evidence):
    (tmp_path / "evidence-test.json").write_text(json.dumps(evidence), "utf-8")
    llm = ask_with_evidence_dir(client, tmp_path)
    assert "<evidence>" in llm.user and "prototype.precision = 3.9%" in llm.user
    # point in time: a miss added to KEV after the replayed day never reaches the prompt
    assert "CVE-2025-1111" in llm.user and "CVE-2026-2222" not in llm.user


def test_no_evidence_file_still_answers(client, tmp_path):
    llm = ask_with_evidence_dir(client, tmp_path)
    assert "No evaluation evidence is available." in llm.user


def test_broken_evidence_file_still_answers(client, tmp_path):
    (tmp_path / "evidence-test.json").write_text('{"window": ', "utf-8")
    llm = ask_with_evidence_dir(client, tmp_path)
    assert "No evaluation evidence is available." in llm.user
