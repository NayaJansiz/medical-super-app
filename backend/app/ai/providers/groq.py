"""Groq provider (OpenAI-compatible chat completions). Needs GROQ_API_KEY."""

import os

from app.ai.errors import AIProviderError
from app.ai.providers.http import post_json, require_env
from app.ai.schemas import AIRequest, AIResponse

URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"


class GroqProvider:
    name = "groq"

    def complete(self, request: AIRequest) -> AIResponse:
        key = require_env("GROQ_API_KEY")
        model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
        data = post_json(
            URL,
            {"Authorization": f"Bearer {key}"},
            {
                "model": model,
                "messages": [m.model_dump() for m in request.messages],
            },
        )
        try:
            text = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIProviderError("unexpected response shape") from None
        if not text:
            raise AIProviderError("empty answer")
        return AIResponse(text=text, provider=self.name)
