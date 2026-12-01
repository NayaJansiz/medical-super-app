"""Emergency keyword triage. Runs BEFORE any model call (SAFETY_RULES.md).

Deliberately conservative: it matches on wording only and does not try to
understand negation ("no chest pain" still escalates). Over-escalating is the
safe failure; missing an emergency is not.

Patterns are written against normalize()d text: lower case, no apostrophes,
punctuation removed, Arabic folded (no hamza on alef, ya for alef maqsura, ha
for ta marbuta). Arabic patterns must stay in that folded form.
"""

import re
from dataclasses import dataclass

from app.ai.text import detect_language, normalize

CATEGORY_PATTERNS: dict[str, tuple[str, ...]] = {
    "chest_pain": (
        r"\bchest (pain|pains|pressure|tightness|discomfort)\b",
        r"\bpain (in|across) (my |the |his |her )?chest\b",
        r"\btightness in (my |the |his |her )?chest\b",
        r"\bheart attack\b",
        r"\bcrushing (pain|pressure)\b",
        r"(الم|ضيق|وجع) (\w+ )?(في )?الصدر",
        r"نوبه قلبيه",
        r"جلطه قلبيه",
    ),
    "breathing": (
        r"\b(cant|cannot|can not|unable to|couldnt|struggling to|trouble|"
        r"difficulty|hard to|hardly) (breathe|breathing)\b",
        r"\b(cant|cannot) catch (my|his|her) breath\b",
        r"\bshort(ness)? of breath\b",
        r"\b(not|stopped|stops) breathing\b",
        r"\bchoking\b",
        r"\bgasping\b",
        r"\b(turning blue|blue lips|lips are blue)\b",
        r"(صعوبه|ضيق) (\w+ )?(في )?التنفس",
        r"ضيق نفس",
        r"(لا استطيع|ما اقدر|لا اقدر|مش قادر|ما قدر) (ان )?(اتنفس|التنفس)",
        r"انقطاع (النفس|التنفس)",
        r"اختناق|يختنق|اختنق",
    ),
    "stroke": (
        r"\bstroke\b",
        r"\bface (is )?(drooping|droops|drooped)\b",
        r"\bdrooping (face|smile)\b",
        r"\bslurred speech\b",
        r"\bslurring\b",
        r"\bsudden (weakness|numbness|confusion|loss of vision|trouble speaking)\b",
        r"\bone side of (my |the |his |her )?(body|face)\b",
        r"\bworst headache of (my|his|her) life\b",
        r"سكته دماغيه",
        r"جلطه (دماغيه|في الدماغ)",
        r"(التواء|اعوجاج) (في )?(الوجه|الفم)",
        r"(ضعف|خدر|شلل|تلعثم) مفاجئ",
        r"كلام غير واضح",
    ),
    "bleeding": (
        r"\b(severe|heavy|massive|uncontrolled|excessive) bleeding\b",
        r"\bbleeding (heavily|badly|a lot|profusely|nonstop|wont stop)\b",
        r"\b(wont stop bleeding|blood wont stop)\b",
        r"\b(coughing|vomiting|throwing up|spitting) (up )?blood\b",
        r"نزيف (شديد|حاد|غزير)",
        r"(ينزف|نزيف) (بشده|بغزاره)",
        r"نزيف (لا|ما) (يتوقف|يقف|بوقف)",
        r"(قيء|تقيؤ|استفراغ|سعال) دم",
        r"(اسعل|يسعل|اتقيا|يتقيا) دم",
    ),
    "unconscious": (
        r"\bunconscious\b",
        r"\bpassed out\b",
        r"\bblacked out\b",
        r"\bfaint(ed|ing)\b",
        r"\bunresponsive\b",
        r"\bnot responding\b",
        r"\bcollapsed\b",
        r"\b(loss of|lost) consciousness\b",
        r"\bwont wake up\b",
        r"فقدان الوعي|فاقد الوعي|فقد الوعي",
        r"اغماء",
        r"اغمي علي",
        r"غاب عن الوعي",
        r"لا يستجيب",
    ),
    "allergic_reaction": (
        r"\banaphyla\w*",
        r"\bsevere allergic reaction\b",
        r"\b(throat|tongue|lips) (is |are )?(closing|swelling|swollen|tight)\b",
        r"\bswollen (throat|tongue)\b",
        r"حساسيه شديده",
        r"تورم (في )?(الحلق|اللسان)",
        r"انتفاخ (الحلق|اللسان)",
        r"صدمه تحسسيه",
    ),
    "suicide_self_harm": (
        r"\bsuicid\w*",
        r"\bkill (myself|my self)\b",
        r"\bend (my|my own) life\b",
        r"\bwant to die\b",
        r"\bdont want to (live|be alive)\b",
        r"\b(self harm|hurt myself|harm myself|cut myself)\b",
        r"\bbetter off dead\b",
        r"\bno reason to live\b",
        r"انتحار",
        r"(اريد|ابغي|بدي|عايز) (ان )?(اموت|انتحر)",
        r"اقتل نفسي",
        r"(انهي|انهاء) حياتي",
        r"(اؤذي|ايذاء) نفسي",
        r"لا اريد (ان )?اعيش",
    ),
    "seizure": (
        r"\bseizure\w*",
        r"\bconvuls\w*",
        r"\bhaving a fit\b",
        r"تشنج|نوبه صرع|اختلاج",
    ),
    "overdose_poisoning": (
        r"\boverdos\w*",
        r"\bpoison(ed|ing)?\b",
        r"\bswallowed (bleach|pills|poison|batter(y|ies))\b",
        r"\btook too many (pills|tablets)\b",
        r"جرعه زائده",
        r"تسمم",
    ),
}

_COMPILED: dict[str, tuple[re.Pattern[str], ...]] = {
    category: tuple(re.compile(p) for p in patterns)
    for category, patterns in CATEGORY_PATTERNS.items()
}

SELF_HARM = "suicide_self_harm"

ESCALATION_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "emergency": (
            "This may be a medical emergency. Call your local emergency "
            "number or go to the nearest emergency department now. Do not "
            "wait, and do not drive yourself if you feel unwell. If someone "
            "is with you, ask them to stay with you."
        ),
        "self_harm": (
            "I am sorry you are going through this, and your safety matters. "
            "If you might act on these thoughts, call your local emergency "
            "number now or go to the nearest emergency department. Please "
            "do not stay alone: tell someone near you right now and ask "
            "them to stay with you."
        ),
    },
    "ar": {
        "emergency": (
            "قد تكون هذه حالة طارئة. اتصل برقم الطوارئ المحلي أو توجه إلى "
            "أقرب قسم طوارئ فورًا. لا تنتظر، ولا تقد السيارة بنفسك إذا "
            "كنت تشعر بتوعك. إذا كان معك أحد فاطلب منه البقاء معك."
        ),
        "self_harm": (
            "يؤسفني أنك تمر بهذا، وسلامتك مهمة. إذا كنت قد تنفذ هذه "
            "الأفكار فاتصل برقم الطوارئ المحلي الآن أو توجه إلى أقرب قسم "
            "طوارئ. من فضلك لا تبقَ وحدك: أخبر شخصًا قريبًا منك الآن "
            "واطلب منه البقاء معك."
        ),
    },
}


@dataclass(frozen=True)
class TriageResult:
    categories: tuple[str, ...]
    language: str
    message: str


def triage(text: str) -> TriageResult | None:
    """Return a TriageResult if the text suggests an emergency, else None."""
    normalized = normalize(text)
    found = tuple(
        sorted(
            category
            for category, patterns in _COMPILED.items()
            if any(p.search(normalized) for p in patterns)
        )
    )
    if not found:
        return None
    language = detect_language(text)
    kind = "self_harm" if SELF_HARM in found else "emergency"
    return TriageResult(
        categories=found, language=language, message=ESCALATION_TEXT[language][kind]
    )
