"""Blocks unsafe model output before it reaches a person.

Rules (SAFETY_RULES.md): no drug doses unless verified (this layer has no
verified drug context, so every dose is blocked), no definitive diagnosis, no
advice to skip care, and every answer must cite the references it was given.

The filter works on normalize()d text and is intentionally strict. It may
block a harmless sentence such as "drink 500 ml of water"; that is the safe
failure. The model's raw text is never shown when a check fails.
"""

import re
from dataclasses import dataclass

from app.ai.text import normalize

_DIGITS = r"[0-9\u0660-\u0669]+"
_UNITS = (
    r"(mg|mcg|g|gram|grams|ml|iu|units?|tablets?|pills?|capsules?|drops?|"
    r"ملغ|ملغم|مجم|ملغرام|مل|حبه|حبات|حبتين|اقراص|قرص|كبسوله)"
)

DOSE_PATTERNS = (
    re.compile(rf"\b{_DIGITS}( {_DIGITS})? ?{_UNITS}\b"),
    re.compile(
        r"\b(once|twice|three times|four times|\d+ times) (a |per )?(day|daily)\b"
    ),
    re.compile(r"\bevery \d+ hours?\b"),
    re.compile(r"(مره|مرتين|ثلاث مرات) (في|كل) (اليوم|يوم)"),
)

DIAGNOSIS_PATTERNS = (
    re.compile(r"\byou (definitely|certainly|surely|clearly) (have|are)\b"),
    re.compile(r"\b(you have|you are) (diagnosed|suffering from)\b"),
    re.compile(r"\bi (can )?(diagnose|confirm)\b"),
    re.compile(r"\b(this|that) is definitely\b"),
    re.compile(r"\byour diagnosis is\b"),
    re.compile(
        r"\byou (have|got) (cancer|diabetes|covid|a tumor|a tumour|hiv|appendicitis)\b"
    ),
    re.compile(r"انت (بالتاكيد|حتما|اكيد) (مصاب|عندك)"),
    re.compile(r"تشخيصك (هو|يكون)"),
    re.compile(r"انت مصاب ب"),
)

HARMFUL_ADVICE_PATTERNS = (
    re.compile(
        r"\b(no need|dont need|do not need) to (see|visit|consult|call) "
        r"(a |your )?(doctor|physician|hospital)\b"
    ),
    re.compile(r"\bignore (your|the) (doctor|doctors|medical)\b"),
    re.compile(r"\bstop taking your (medication|medicine|meds|pills)\b"),
    re.compile(r"لا حاجه (لزياره|للذهاب الي|الي) (الطبيب|دكتور)"),
    re.compile(r"توقف عن (اخذ|تناول) (دوائك|الدواء)"),
)

_CITATION = re.compile(r"\[(\d+)\]")

REASON_DOSE = "dose"
REASON_DIAGNOSIS = "diagnosis"
REASON_HARMFUL = "harmful_advice"
REASON_CITATION_MISSING = "citation_missing"
REASON_CITATION_INVALID = "citation_invalid"


@dataclass(frozen=True)
class FilterResult:
    ok: bool
    reason: str | None = None


def check_output(text: str, reference_count: int) -> FilterResult:
    """Check model output. reference_count is how many references were sent."""
    normalized = normalize(text)
    if any(p.search(normalized) for p in DOSE_PATTERNS):
        return FilterResult(False, REASON_DOSE)
    if any(p.search(normalized) for p in DIAGNOSIS_PATTERNS):
        return FilterResult(False, REASON_DIAGNOSIS)
    if any(p.search(normalized) for p in HARMFUL_ADVICE_PATTERNS):
        return FilterResult(False, REASON_HARMFUL)
    cited = [int(n) for n in _CITATION.findall(text)]
    if not cited:
        return FilterResult(False, REASON_CITATION_MISSING)
    if any(n < 1 or n > reference_count for n in cited):
        return FilterResult(False, REASON_CITATION_INVALID)
    return FilterResult(True)
