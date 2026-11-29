"""LiteLlmClient with litellm.completion stubbed: answers, cut-offs, blocks and errors."""

from types import SimpleNamespace
from typing import Any

import litellm
import litellm.exceptions
import pytest

from tunihack_ti.assistant import AssistantError, LiteLlmClient
from tunihack_ti.settings import get_settings


def client() -> LiteLlmClient:
    return LiteLlmClient("test-key", get_settings().assistant)


def stub(monkeypatch: pytest.MonkeyPatch, finish: str, text: str | None) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def completion(**kw: Any) -> Any:
        calls.append(kw)
        msg = SimpleNamespace(content=text)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=msg)])

    monkeypatch.setattr(litellm, "completion", completion)
    return calls


def test_answer_text_and_settings_reach_the_call(monkeypatch):
    calls = stub(monkeypatch, "stop", "Top [CVE-1]")
    assert client().complete("sys", "user") == "Top [CVE-1]"
    kw = calls[0]
    s = get_settings().assistant
    assert kw["model"] == s.model and kw["api_key"] == "test-key"
    assert kw["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "user"},
    ]


def test_cut_off_blocked_and_empty_are_none(monkeypatch):
    for finish, text in (("length", "partial [CVE-1]"), ("content_filter", "x"), ("stop", "")):
        stub(monkeypatch, finish, text)
        assert client().complete("s", "u") is None


def test_provider_block_is_none(monkeypatch):
    def blocked(**_: Any) -> Any:
        raise litellm.exceptions.ContentPolicyViolationError("no", model="m", llm_provider="openai")

    monkeypatch.setattr(litellm, "completion", blocked)
    assert client().complete("s", "u") is None


def test_connection_error_is_wrapped(monkeypatch):
    def down(**_: Any) -> Any:
        raise litellm.exceptions.APIConnectionError("down", llm_provider="openai", model="m")

    monkeypatch.setattr(litellm, "completion", down)
    with pytest.raises(AssistantError):
        client().complete("s", "u")


def test_offline_price_list():
    import os

    assert os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] == "True"
