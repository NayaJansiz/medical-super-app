"""The interface every AI provider must implement."""

from typing import Protocol

from app.ai.schemas import AIRequest, AIResponse


class Provider(Protocol):
    @property
    def name(self) -> str: ...

    def complete(self, request: AIRequest) -> AIResponse: ...
