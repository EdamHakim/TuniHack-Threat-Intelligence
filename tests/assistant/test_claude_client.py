"""ClaudeClient against a fake SDK: text joined, refusals become None, errors wrapped."""

from types import SimpleNamespace
from typing import Any, cast

import anthropic
import httpx2
import pytest

from tunihack_ti.assistant import AssistantError, ClaudeClient
from tunihack_ti.settings import get_settings


def fake_sdk(create: Any) -> anthropic.Anthropic:
    return cast(
        anthropic.Anthropic,
        SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create))),
    )


def reply(stop: str, *texts: str) -> Any:
    blocks = [SimpleNamespace(type="thinking", thinking="")] + [
        SimpleNamespace(type="text", text=t) for t in texts
    ]
    return lambda **_: SimpleNamespace(stop_reason=stop, content=blocks)


def test_text_blocks_are_joined():
    c = ClaudeClient(fake_sdk(reply("end_turn", "a ", "[CVE-1]")), get_settings().assistant)
    assert c.complete("s", "u") == "a [CVE-1]"


def test_refusal_and_cut_off_are_none():
    for stop in ("refusal", "max_tokens"):
        c = ClaudeClient(fake_sdk(reply(stop, "partial [CVE-1]")), get_settings().assistant)
        assert c.complete("s", "u") is None


def test_connection_error_is_wrapped():
    def boom(**_: Any) -> Any:
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x"))

    with pytest.raises(AssistantError):
        ClaudeClient(fake_sdk(boom), get_settings().assistant).complete("s", "u")
