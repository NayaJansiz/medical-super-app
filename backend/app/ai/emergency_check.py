"""The second emergency check: a model judges the meaning of the question.

It runs for every question that the keywords (triage.py) did not flag, before
anything else is done with it. It can only add an emergency, never remove one.
If it gives no clear verdict, the question is not answered at all.
"""

import re
from pathlib import Path
from typing import Literal

from app.ai import gateway
from app.ai.errors import AIProviderError, AIUnavailableError
from app.ai.schemas import AIRequest, Message
from app.ai.triage import SELF_HARM

TASK = "emergency_check"
PROMPT_VERSION = "emergency_check.v1"
PROMPT_PATH = Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"

# The category the answer and the audit log show when the model raised it.
SECOND_CHECK = "second_check"

Verdict = Literal["none", "medical", "self_harm"]
_VERDICTS = re.compile(r"(?<![a-z_])(self_harm|medical|none)(?![a-z_])")


def read_verdict(reply: str) -> Verdict:
    """The verdict in a reply. An emergency word wins; no word is an error."""
    found = set(_VERDICTS.findall(reply.lower()))
    if "self_harm" in found:
        return "self_harm"
    if "medical" in found:
        return "medical"
    # "none" must stand alone: "none of this can wait" is not a verdict.
    if re.sub(r"[^a-z]", "", reply.lower()) == "none":
        return "none"
    raise AIProviderError("no clear emergency verdict")


def check(question: str, timeout: float) -> Verdict:
    """Ask the model. Raises an AIGatewayError when there is no verdict."""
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
    if gateway.is_live() and response.provider == gateway.MOCK:
        raise AIUnavailableError("the emergency check needs a real provider")
    return read_verdict(response.text)


def category(verdict: Verdict) -> str:
    return SELF_HARM if verdict == "self_harm" else SECOND_CHECK
