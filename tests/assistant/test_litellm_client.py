"""LiteLlmClient with litellm.completion stubbed: answers, cut-offs, blocks and errors."""

from types import SimpleNamespace
from typing import Any

import litellm
import litellm.exceptions
import pytest
from pydantic import HttpUrl

from tunihack_ti.assistant import AssistantError, LiteLlmClient
from tunihack_ti.settings import Assistant, get_settings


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
    assert kw["reasoning_effort"] == s.reasoning_effort and kw["drop_params"] is True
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
    from litellm.litellm_core_utils.get_model_cost_map import _uses_bundled_map_only

    assert _uses_bundled_map_only()


def test_no_choices_is_none(monkeypatch):
    monkeypatch.setattr(litellm, "completion", lambda **_: SimpleNamespace(choices=[]))  # pyright: ignore[reportUnknownLambdaType]
    assert client().complete("s", "u") is None


def test_real_call_to_a_dead_host_is_wrapped(monkeypatch):
    """No stub: retries and timeouts run through litellm for real, against a closed local port."""
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("OPENAI_API_BASE", "http://127.0.0.1:9")
    # an explicit dead api_base, so the suite never reaches a proxy running on this machine
    dead = HttpUrl("http://127.0.0.1:9")
    s = get_settings().assistant.model_copy(
        update={"timeout_s": 1.0, "max_retries": 1, "api_base": dead}
    )
    with pytest.raises(AssistantError):
        LiteLlmClient("test-key", s).complete("s", "u")


def test_api_base_reaches_the_call(monkeypatch):
    calls = stub(monkeypatch, "stop", "ok [CVE-1]")
    s = get_settings().assistant.model_copy(update={"api_base": HttpUrl("http://127.0.0.1:4000")})
    LiteLlmClient("k", s).complete("s", "u")
    assert calls[0]["api_base"].startswith("http://127.0.0.1:4000")


def test_api_base_defaults_to_none():
    s = Assistant.model_validate({**get_settings().assistant.model_dump(), "api_base": None})
    assert s.api_base is None


def test_rejected_proxy_key_is_wrapped(monkeypatch):
    def denied(**_: Any) -> Any:
        raise litellm.exceptions.AuthenticationError(
            "bad key", llm_provider="litellm_proxy", model="m"
        )

    monkeypatch.setattr(litellm, "completion", denied)
    with pytest.raises(AssistantError):
        client().complete("s", "u")
