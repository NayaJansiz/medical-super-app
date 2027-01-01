"""Turns a conversation into notes for the doctor.

The notes say what the person said, and what they could ask. They are a draft
that the person corrects on the screen. A line is left out when it has a number
that the person never wrote, when it sounds like a diagnosis or like advice, or
when it has the wrong form. The facts from the record are added by the app, not
by a model.
"""

import re
from pathlib import Path

from pydantic import BaseModel

from app.ai import conversation, gateway
from app.ai.conversation import Turn
from app.ai.errors import AIProviderError, AIUnavailableError
from app.ai.output_filter import REASON_DOSE, check_question, unsafe_words
from app.ai.privacy import DIGITS
from app.ai.schemas import AIRequest, Message

TASK = "doctor_page"
PROMPT_VERSION = "doctor_page.v1"
PROMPT_PATH = Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"

STORY = "STORY:"
MAX_TURNS = 12
MAX_STORY = 6
MAX_QUESTIONS = 5
MAX_LINE_CHARS = 300

_NUMBER = re.compile(r"\d+")


class DoctorPage(BaseModel):
    story: list[str]
    questions: list[str]


def _numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(text.translate(DIGITS)))


def _may_stay(line: str, known: set[str]) -> bool:
    # An amount is fine here only because the person wrote that number.
    return (
        0 < len(line) <= MAX_LINE_CHARS
        and _numbers(line) <= known
        and unsafe_words(line) in (None, REASON_DOSE)
    )


def read_page(reply: str, history: tuple[Turn, ...]) -> DoctorPage:
    if reply.strip(" .\n").upper() == "NONE":
        return DoctorPage(story=[], questions=[])
    known = {number for turn in history for number in _numbers(turn.question)}
    story, questions = [], []
    for line in (line.strip() for line in reply.split("\n")):
        if line.startswith(STORY):
            fact = line.removeprefix(STORY).strip()
            if _may_stay(fact, known):
                story.append(fact)
        elif line.startswith(conversation.ASK):
            question = line.removeprefix(conversation.ASK).strip()
            if check_question(question).ok:
                questions.append(question)
    if not story:
        raise AIProviderError("no usable line for the page")
    return DoctorPage(story=story[:MAX_STORY], questions=questions[:MAX_QUESTIONS])


def write(
    history: tuple[Turn, ...], language: str, names: tuple[str, ...]
) -> DoctorPage:
    """Ask the model. Raises an AIGatewayError when there is no usable reply."""
    earlier = conversation.prepare(history, names, MAX_TURNS)
    name = "Arabic" if language == "ar" else "English"
    response = gateway.complete(
        AIRequest(
            task=TASK,
            messages=[
                Message(
                    role="system",
                    content=f"{PROMPT_PATH.read_text('utf-8')}\nLanguage: {name}.",
                ),
                Message(role="user", content=conversation.as_block(earlier)),
            ],
        )
    )
    if gateway.is_live() and response.provider == gateway.MOCK:
        raise AIUnavailableError("the page needs a real provider")
    return read_page(response.text, earlier)
