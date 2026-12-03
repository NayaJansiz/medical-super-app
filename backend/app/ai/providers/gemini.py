"""Google Gemini provider (generateContent). Needs GEMINI_API_KEY."""

import os
from typing import Any
from urllib.parse import quote

from app.ai.errors import AIProviderError
from app.ai.providers.http import post_json, require_env
from app.ai.schemas import AIRequest, AIResponse

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


class GeminiProvider:
    name = "gemini"

    def complete(self, request: AIRequest) -> AIResponse:
        key = require_env("GEMINI_API_KEY")
        model = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
        payload: dict[str, Any] = {
            "contents": [
                {
                    "role": "model" if m.role == "assistant" else "user",
                    "parts": [{"text": m.content}],
                }
                for m in request.messages
                if m.role != "system"
            ]
        }
        system = "\n".join(m.content for m in request.messages if m.role == "system")
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        data = post_json(
            f"{BASE_URL}/{quote(model, safe='')}:generateContent",
            {"x-goog-api-key": key},
            payload,
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(
                p.get("text", "") for p in parts if not p.get("thought")
            ).strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIProviderError("unexpected response shape") from None
        if not text:
            raise AIProviderError("empty answer")
        return AIResponse(text=text, provider=self.name)
