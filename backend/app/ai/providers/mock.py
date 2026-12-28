"""Mock provider: canned answers, no network, no quota."""

import re

from app.ai.schemas import AIRequest, AIResponse

CANNED_RESPONSES: dict[str, str] = {
    "chat": "This is a mock chat response.",
    "summarize": "This is a mock summary.",
    # The mock judges nothing. A hosted site never uses it.
    "emergency_check": "none",
}
DEFAULT_RESPONSE = "This is a mock response."

# Matches the first numbered reference line built by app.ai.assistant:
# "[1] Title (source): text"
_FIRST_REFERENCE = re.compile(r"^\[1\] .*? \(.*?\): (.*)$", re.MULTILINE)


class MockProvider:
    name = "mock"

    def complete(self, request: AIRequest) -> AIResponse:
        if request.task == "assistant":
            return AIResponse(text=self._assistant_text(request), provider=self.name)
        text = CANNED_RESPONSES.get(request.task, DEFAULT_RESPONSE)
        return AIResponse(text=text, provider=self.name)

    @staticmethod
    def _assistant_text(request: AIRequest) -> str:
        """Echo the first reference with a citation, like a well-behaved model."""
        user_text = request.messages[-1].content
        match = _FIRST_REFERENCE.search(user_text)
        if match is None:
            return "I do not know."
        return f"{match.group(1)} [1]"
