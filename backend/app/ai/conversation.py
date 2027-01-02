"""What was said before the new message.

The browser keeps the conversation and sends it along; the server stores none of
it. So it is data that anyone could have written, also the "answers": every step
gets it inside a marked block, and every new answer goes through all the checks.
"""

import re

from pydantic import BaseModel

from app.ai.privacy import redact
from app.ai.text import detect_language

MAX_TURNS = 4
# The start of an answer is enough to know what "it" means in the next question.
MAX_ANSWER_CHARS = 1200
# After this many questions back in a row, the next reply must be an answer.
MAX_ASKED = 2

# It starts a line that is a question back to the person (see the prompt).
ASK = "ASK:"

MUST_ANSWER = "(You have asked enough. Do not use ASK. Answer now.)"

_ASKED = re.compile(r"[?\u061f]$")


class Turn(BaseModel):
    question: str
    answer: str

    def asked_back(self) -> bool:
        """The reply was a question: it ends with one and cites nothing."""
        first = self.answer.strip().split("\n\n")[0]
        return bool(_ASKED.search(first)) and "[" not in first


def prepare(
    history: tuple[Turn, ...], names: tuple[str, ...], turns: int = MAX_TURNS
) -> tuple[Turn, ...]:
    """The last turns, without personal details."""
    return tuple(
        Turn(
            question=redact(turn.question, names),
            answer=redact(turn.answer, names)[:MAX_ANSWER_CHARS],
        )
        for turn in history[-turns:]
    )


def language_of(text: str, history: tuple[Turn, ...]) -> str:
    """The language to reply in. "72" has none, so the message before it decides."""
    messages = [text, *(turn.question for turn in reversed(history))]
    with_words = (m for m in messages if any(char.isalpha() for char in m))
    return detect_language(next(with_words, text))


def must_answer(history: tuple[Turn, ...]) -> bool:
    last = history[-MAX_ASKED:]
    return len(last) == MAX_ASKED and all(turn.asked_back() for turn in last)


def split_question(text: str) -> tuple[str, str, bool]:
    """Take the question to the person out of a reply.

    Returns the rest of the reply, the question ("" when there is none) and
    whether the question came first. Models often ask first and then go on
    without waiting, or write the question twice.
    """
    question = ""
    asks_first = False
    rest: list[str] = []
    lines = [line.strip() for line in text.split("\n")]
    questions = [
        line.removeprefix(ASK).strip() for line in lines if line.startswith(ASK)
    ]
    for line in lines:
        if line and line.removeprefix(ASK).strip() in questions:
            if not question:
                question = questions[0]
                asks_first = not any(rest)
        else:
            rest.append(line)
    return "\n".join(rest).strip(), question, asks_first


def clean(text: str) -> str:
    """Without the marks that start and end a block of data."""
    return text.replace("<<<", "").replace(">>>", "")


def as_block(history: tuple[Turn, ...]) -> str:
    """The earlier turns as data for a prompt. Empty when there are none."""
    if not history:
        return ""
    lines = [
        f"Person: {clean(turn.question)}\nApp: {clean(turn.answer)}" for turn in history
    ]
    return "<<<EARLIER\n" + "\n".join(lines) + "\nEARLIER>>>\n"
