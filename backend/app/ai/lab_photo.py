"""Reads a photo of a lab report into rows. It explains nothing.

The rows are a draft: the person compares them with the paper on the screen. A
line that does not fit the strict format is counted as unread and never guessed.
Which results are outside the printed range is worked out from the numbers, not
by a model.

KNOWN LIMIT: a name printed on the report is part of the picture, so privacy.py
cannot remove it. The screen lets the person cover it before the picture leaves
the phone, and Gate G3 applies to real reports.
"""

import math
import re
from pathlib import Path

from pydantic import BaseModel

from app.ai import gateway
from app.ai.errors import AIProviderError, AIUnavailableError
from app.ai.privacy import DIGITS
from app.ai.schemas import AIRequest, Message

TASK = "lab_photo"
PROMPT_VERSION = "lab_photo.v1"
PROMPT_PATH = Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"

MAX_ROWS = 60
MAX_NAME_CHARS = 80
MAX_UNIT_CHARS = 20

# "1,250" could be 1.25 or 1250, so three digits after a comma are not accepted.
_NUMBER = re.compile(r"\d{1,7}(?:\.\d{1,4}|,\d{1,2})?")
_MISSING = {"", "-"}


class LabRow(BaseModel):
    name: str
    value: float
    unit: str
    # The range printed on the report. None when there is none.
    low: float | None
    high: float | None


class LabReport(BaseModel):
    results: list[LabRow]
    # Lines on the report that could not be read.
    unread: int


def _number(text: str) -> float:
    plain = text.translate(DIGITS).replace("\u066b", ".")
    if not _NUMBER.fullmatch(plain):
        raise ValueError("not a plain number")
    return float(plain.replace(",", "."))


def _row(line: str) -> LabRow | None:
    parts = [part.strip() for part in line.strip().strip("|").split("|")]
    if len(parts) != 5:
        return None
    name, value, unit, low, high = parts
    if not name or len(name) > MAX_NAME_CHARS or len(unit) > MAX_UNIT_CHARS:
        return None
    try:
        row = LabRow(
            name=name,
            value=_number(value),
            unit="" if unit == "-" else unit,
            low=None if low in _MISSING else _number(low),
            high=None if high in _MISSING else _number(high),
        )
    except ValueError:
        return None
    lowest = -math.inf if row.low is None else row.low
    return row if row.high is None or lowest < row.high else None


def read_rows(reply: str) -> LabReport:
    lines = [line for line in reply.split("\n") if line.strip()]
    if len(lines) > MAX_ROWS:
        raise AIProviderError("too many lines for one report")
    if [line.strip(" .").upper() for line in lines] == ["NONE"]:
        return LabReport(results=[], unread=0)
    rows = [_row(line) for line in lines]
    results = [row for row in rows if row is not None]
    return LabReport(results=results, unread=len(rows) - len(results))


def read(jpeg_base64: str) -> LabReport:
    """Ask the model. Raises an AIGatewayError when there is no usable reply."""
    response = gateway.complete(
        AIRequest(
            task=TASK,
            messages=[
                Message(role="system", content=PROMPT_PATH.read_text("utf-8")),
                Message(
                    role="user",
                    content="The photo of the report:",
                    image=f"data:image/jpeg;base64,{jpeg_base64}",
                ),
            ],
        )
    )
    if gateway.is_live() and response.provider == gateway.MOCK:
        raise AIUnavailableError("reading a photo needs a real provider")
    return read_rows(response.text)
