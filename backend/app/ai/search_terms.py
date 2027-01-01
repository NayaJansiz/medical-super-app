"""A model turns a question in any language or dialect into English terms.

It runs after the emergency check. It only chooses what to search for: a wrong
term can find the wrong page, never add a claim to the answer.
"""

import re
from pathlib import Path

from app.ai import gateway
from app.ai.errors import AIProviderError, AIUnavailableError
from app.ai.schemas import AIRequest, Message

TASK = "search_terms"
PROMPT_VERSION = "search_terms.v1"
PROMPT_PATH = Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"

MAX_TERMS = 4
MAX_REPLY_CHARS = 300

_NUMBERING = re.compile(r"^\s*(?:\d+[.)]|[-*])\s*")


def read_terms(reply: str) -> list[str]:
    """The terms in a reply, or none when the question is not about health."""
    if len(reply) > MAX_REPLY_CHARS:
        raise AIProviderError("the reply is not a list of search terms")
    terms = [
        _NUMBERING.sub("", part).strip(" .\"'") for part in re.split(r"[,\n]", reply)
    ]
    return [term for term in terms if term and term.lower() != "none"][:MAX_TERMS]


def find(question: str, timeout: float) -> list[str]:
    """Ask the model. Raises an AIGatewayError when there is no usable reply."""
    data = question.replace("<<<", "").replace(">>>", "")
    response = gateway.complete(
        AIRequest(
            task=TASK,
            messages=[
                Message(role="system", content=PROMPT_PATH.read_text("utf-8")),
                Message(role="user", content=f"<<<MESSAGE\n{data}\nMESSAGE>>>"),
            ],
        ),
        timeout,
    )
    if response.provider == gateway.MOCK:
        raise AIUnavailableError("the search needs a real provider")
    return read_terms(response.text)
