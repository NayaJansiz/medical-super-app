"""Any service with an OpenAI-style "chat completions" address.

Almost every host of open models has one, so changing provider means changing
settings, not code. There are two slots, each with an address, a model and a key:

- primary:  AI_BASE_URL, AI_MODEL, AI_API_KEY
- fallback: AI_FALLBACK_BASE_URL, AI_FALLBACK_MODEL, AI_FALLBACK_API_KEY

AI_THINKING=off (or AI_FALLBACK_THINKING=off) asks an open model to answer
without reasoning first. That is much faster, but not every host accepts it.
"""

import os
import re
from typing import Any

from app.ai.errors import AIConfigError, AIProviderError
from app.ai.providers.http import post_json, require_env
from app.ai.schemas import AIRequest, AIResponse, Message

PREFIXES = {"primary": "AI", "fallback": "AI_FALLBACK"}

# Some models write their reasoning into the answer. It is not the answer.
_THINKING = re.compile(r"\A\s*<think>.*?</think>", re.DOTALL)


def _as_json(message: Message) -> dict[str, Any]:
    if message.image is None:
        return {"role": message.role, "content": message.content}
    return {
        "role": message.role,
        "content": [
            {"type": "text", "text": message.content},
            {"type": "image_url", "image_url": {"url": message.image}},
        ],
    }


class OpenAICompatProvider:
    def __init__(self, slot: str) -> None:
        self.name = slot
        self._prefix = PREFIXES[slot]

    def is_configured(self) -> bool:
        return bool(os.environ.get(f"{self._prefix}_BASE_URL", "").strip())

    def complete(self, request: AIRequest) -> AIResponse:
        base = require_env(f"{self._prefix}_BASE_URL").rstrip("/")
        if not base.startswith("https://"):
            raise AIConfigError(f"{self._prefix}_BASE_URL must start with https://")
        key = require_env(f"{self._prefix}_API_KEY")
        payload: dict[str, Any] = {
            "model": require_env(f"{self._prefix}_MODEL"),
            "messages": [_as_json(message) for message in request.messages],
        }
        if os.environ.get(f"{self._prefix}_THINKING", "").strip().lower() == "off":
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        data = post_json(
            f"{base}/chat/completions",
            {"Authorization": f"Bearer {key}"},
            payload,
        )
        try:
            choice = data["choices"][0]
            text = _THINKING.sub("", choice["message"]["content"]).strip()
            finish = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIProviderError("unexpected response shape") from None
        # A health answer that stops halfway can lose its warning.
        if finish not in (None, "stop"):
            raise AIProviderError("incomplete answer")
        if not text or "<think>" in text:
            raise AIProviderError("empty answer")
        return AIResponse(text=text, provider=self.name)
