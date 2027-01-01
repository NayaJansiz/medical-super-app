"""Steps that the assistant can prepare. It never carries one out.

The model that names the topic may reply with one command instead ("do: ...").
This module reads it strictly: a command that is not on the list is refused, and
every number must stand in what the person wrote. The person then sees the step
on the screen and taps to confirm; the tap uses the same checked API as the
app's own pages.
"""

import re
from typing import Literal

from pydantic import BaseModel

from app.ai.errors import AIProviderError
from app.ai.privacy import DIGITS
from app.ai.text import normalize

PREFIX = "do:"

# Added to the search prompt, only for people who can use these steps.
WITH_ACTIONS = """

The person can also ask the app to do something. When the new message asks for
one of these steps, reply with only that line:
- do: save pressure 135/85 (write down a blood pressure; upper/lower number)
- do: save sugar 110 (write down a blood sugar)
- do: save weight 70 (write down a weight)
- do: doctor cardiology, قلبية (book a visit or find a doctor; name the
  specialty in English and in Arabic only when the message names one or names a
  part of the body, otherwise reply: do: doctor)
- do: open card (show the health card or its QR code)
- do: open readings (see earlier readings, or write one down that was not
  measured now)
- do: open visits (see, change or cancel booked visits)
Copy the numbers exactly as the person wrote them: 13 over 8 is 13/8. Leave out
numbers that are missing, never invent one. When an earlier message asked to
save and the new one gives or corrects the numbers, reply with the whole step.
Someone who tells a number and asks what it means or what to do about it has a
question: name its topic as usual."""

Page = Literal["card", "readings", "visits"]
Measured = Literal["blood_pressure", "blood_sugar", "weight"]

_KINDS: dict[str, Measured] = {
    "pressure": "blood_pressure",
    "sugar": "blood_sugar",
    "weight": "weight",
}
_COMMAND = re.compile(
    r"do:\s*(?:save (?P<kind>pressure|sugar|weight)\b(?P<numbers>[\d.,/\s]*)"
    r"|(?P<doctor>doctor)\b(?P<specialty>[^\d\n]*)"
    r"|open (?P<page>card|readings|visits)\W*)",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\d+(?:[.,\u066b]\d+)?")
# The app stores mg/dL and kg only.
_OTHER_UNIT = re.compile(
    r"mmol|\blbs?\b|pounds?\b|\bstones?\b|ميلي ?مول|باوند|رطل", re.IGNORECASE
)
# "13 over 8" is how many people say 130 over 80.
_CENTIMETRES_BELOW = 30


class SaveReading(BaseModel):
    kind: Measured
    # Empty when the person has to say them (again).
    numbers: tuple[float, ...] = ()


class FindDoctor(BaseModel):
    specialties: tuple[str, ...] = ()


class OpenPage(BaseModel):
    page: Page


Wanted = SaveReading | FindDoctor | OpenPage


def _numbers(text: str) -> list[float]:
    found = _NUMBER.findall(text.translate(DIGITS))
    return [float(re.sub(r"[,\u066b]", ".", number)) for number in found]


def _reading(kind: Measured, numbers: list[float], said: tuple[str, ...]) -> Wanted:
    unclear = SaveReading(kind=kind)
    known = {number for text in said for number in _numbers(text)}
    wanted = 2 if kind == "blood_pressure" else 1
    if len(numbers) != wanted or not known.issuperset(numbers):
        return unclear
    if any(_OTHER_UNIT.search(text) for text in said):
        return unclear
    if kind == "blood_pressure" and max(numbers) < _CENTIMETRES_BELOW:
        numbers = [round(number * 10, 1) for number in numbers]
    return SaveReading(kind=kind, numbers=tuple(numbers))


def read(command: str, said: tuple[str, ...]) -> Wanted:
    """`said`: the person's own messages. Raises when it is not a known command."""
    match = _COMMAND.fullmatch(command.strip())
    if match is None:
        raise AIProviderError("not a known step")
    if match["kind"]:
        return _reading(_KINDS[match["kind"].lower()], _numbers(match["numbers"]), said)
    if match["page"]:
        return OpenPage.model_validate({"page": match["page"].lower()})
    parts = (normalize(part) for part in re.split(r"[,\u060c]", match["specialty"]))
    return FindDoctor(specialties=tuple(part for part in parts if part))


_DEMO = (
    (r"\b(?:save|سجل\w*|احفظ\w*)\b.*(?:pressure|ضغط)", "save pressure"),
    (r"\b(?:save|سجل\w*|احفظ\w*)\b.*(?:sugar|سكر)", "save sugar"),
    (r"\b(?:save|سجل\w*|احفظ\w*)\b.*(?:weight|وزن)", "save weight"),
    (r"\b(?:book|احجز\w*)\b.*(?:doctor|visit|دكتور|طبيب|موعد)", "doctor"),
    (r"\b(?:open|show|افتح\w*|فرجيني)\b.*(?:card|بطاق)", "open card"),
)


def demo(text: str) -> str:
    """The command for a few plain sentences, for the demo without a model."""
    plain = normalize(text)
    for pattern, command in _DEMO:
        if re.search(pattern, plain):
            numbers = _NUMBER.findall(text.translate(DIGITS))
            if command.startswith("save"):
                command = f"{command} {'/'.join(numbers)}"
            return f"{PREFIX} {command}"
    return ""
