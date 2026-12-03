"""LLM access for the assistant, through LiteLLM so the provider is one line in settings.yaml."""

import os
from abc import ABC, abstractmethod

# LiteLLM downloads its model price list at import unless told not to; the demo runs offline
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
os.environ.setdefault("LITELLM_OFFLINE_MODE", "True")  # also tokenizers and header lists

# Windows / corporate TLS inspection: use the OS trust store so tiktoken + Groq HTTPS work
try:
    import truststore  # noqa: E402

    truststore.inject_into_ssl()
except ImportError:
    pass

import litellm  # noqa: E402  # must follow the env var above
import litellm.exceptions  # noqa: E402
import openai  # noqa: E402  # LiteLLM's exceptions subclass openai.APIError

from tunihack_ti.assistant.exceptions import AssistantError  # noqa: E402
from tunihack_ti.settings import Assistant  # noqa: E402

litellm.suppress_debug_info = True  # no "Give Feedback" banners on stdout

# finish reasons with no usable answer: cut off mid-sentence, or blocked by the provider
NO_ANSWER = frozenset({"length", "content_filter"})


class LlmClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str) -> str | None:
        """The model's text, or None when it declined or was cut off."""


class LiteLlmClient(LlmClient):
    def __init__(self, api_key: str, settings: Assistant) -> None:
        self._api_key = api_key
        self._settings = settings

    def complete(self, system: str, user: str) -> str | None:
        try:
            resp = litellm.completion(
                model=self._settings.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                max_tokens=self._settings.max_tokens,
                timeout=self._settings.timeout_s,
                num_retries=self._settings.max_retries,
                api_key=self._api_key,
                api_base=str(self._settings.api_base) if self._settings.api_base else None,
                reasoning_effort=self._settings.reasoning_effort,
                drop_params=True,  # a swapped-in model without reasoning_effort ignores it
            )
        except litellm.exceptions.ContentPolicyViolationError:
            return None
        except openai.APIError as e:
            raise AssistantError(f"LLM error: {type(e).__name__}") from e
        choices = resp.choices  # pyright: ignore[reportAttributeAccessIssue]  # non-streaming
        if not choices:
            return None
        choice = choices[0]
        if choice.finish_reason in NO_ANSWER:
            return None
        text = choice.message.content or None
        # some Groq "gpt-oss" replies put the final answer in a provider field when content is empty
        if not text:
            extra = getattr(choice.message, "model_extra", None) or {}
            for key in ("reasoning_content", "answer"):
                val = extra.get(key)
                if isinstance(val, str) and val.strip():
                    text = val
                    break
        return text
