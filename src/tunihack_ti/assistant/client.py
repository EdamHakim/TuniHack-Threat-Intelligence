"""LLM access for the assistant. One interface so the provider stays swappable (DISCLOSURE)."""

from abc import ABC, abstractmethod

import anthropic

from tunihack_ti.assistant.exceptions import AssistantError
from tunihack_ti.settings import Assistant

# server-side fallback: a safety decline (CVE questions can trip the cyber classifier) is
# re-run on another model inside the same call instead of failing
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LlmClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str) -> str | None:
        """The model's text, or None when it declined or was cut off."""


class ClaudeClient(LlmClient):
    def __init__(self, sdk: anthropic.Anthropic, settings: Assistant) -> None:
        self._sdk = sdk
        self._settings = settings

    def complete(self, system: str, user: str) -> str | None:
        try:
            msg = self._sdk.beta.messages.create(
                model=self._settings.model,
                max_tokens=self._settings.max_tokens,
                output_config={"effort": self._settings.effort},
                betas=[FALLBACK_BETA],
                fallbacks="default",
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIConnectionError as e:
            raise AssistantError(f"LLM unreachable: {e}") from e
        except anthropic.APIStatusError as e:
            raise AssistantError(f"LLM error {e.status_code}") from e
        # a refusal has nothing to show; a cut-off answer may have lost its last claim's citation
        if msg.stop_reason in ("refusal", "max_tokens"):
            return None
        return "".join(b.text for b in msg.content if b.type == "text") or None


def make_claude_client(api_key: str, settings: Assistant) -> ClaudeClient:
    sdk = anthropic.Anthropic(
        api_key=api_key, timeout=settings.timeout_s, max_retries=settings.max_retries
    )
    return ClaudeClient(sdk, settings)
