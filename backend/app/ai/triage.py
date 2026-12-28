"""Emergency keyword triage. Runs BEFORE any model call (SAFETY_RULES.md).

KNOWN LIMIT (25 Dec 2026): keywords only catch wording someone thought of. On
two rounds of 30 newly written phrases they missed 20 and then 21 before being
extended. Never treat "no match" as "not an emergency": replies that do not
answer carry the emergency line, and emergency_check.py asks a model next.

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
        r"\bchest (\w+ ){0,3}(hurts?|hurting|aches|aching|pain|tight|heavy|pressure)\b",
        r"\b(hurts?|pain|pressure|tight|squeezing|crushing) (\w+ ){0,5}chest\b",
        r"\bصدر(ي|ه|ها|و)? (\w+ ){0,3}(ب?يوجع|ب?يؤلم|واجع|وجع|ضاغط|مقبوض)",
        r"(وجع|يؤلم|الم|ضغط|ضيق|ثقل|نغز)\w* (\w+ ){0,3}(ب|بال|ال|ع|عال)?صدر",
        r"\b(sitting|weight|elephant|brick|pressing) (\w+ ){0,2}on "
        r"(my|his|her) chest\b",
        r"\b(قلب)(ي|ه|ها|و) (\w+ ){0,2}(ب?يوجع|واجع)",
        r"\b(حجر|تقل|ثقل|شي) (\w+ )?(علي|ع) صدر",
        r"\bماسك\w* (\w+ )?صدر",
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
        r"\b(cant|cannot|can not) (\w+ ){0,2}(breathe|breath|get air)\b",
        r"\b(struggling|fighting) for (breath|air)\b",
        r"\bو?(ما|مو|مش|لا|لم) (\w+ ){0,3}[ايتنب]?تنفس",
        r"\bو?(ما|مو|مش) (\w+ ){0,3}(اخد|اخذ|ياخد|ياخذ|تاخد|تاخذ) نفس\b",
        r"\bنفس(ي|ه|ها|و) (\w+ )?(مقطوع|ضيق|عم ينقطع|انقطع)",
        r"\b(turning|turned|going|gone) (\w+ )?(blue|grey|gray)\b",
        r"\bbreathing (very |really |so )?(fast|rapidly|heavily)\b",
        r"\b(وجه|شفاف|شفايف|شفاه)\w* (\w+ )?(ازرق|زرق|زرقا)",
        r"\bdrown(ed|ing)\b",
        r"(غرق|غرقت|عم يغرق)\b",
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
        r"\b(cant|cannot) (feel|move) (my|his|her|one) "
        r"(\w+ )?(arm|leg|face|side|hand)\b",
        r"\b(words|speech) (\w+ ){0,3}(wrong|slurred|jumbled|garbled)\b",
        r"\b(suddenly|sudden) (\w+ ){0,3}(cant|cannot) (speak|talk|see)\b",
        r"\b(arm|face|side) (\w+ ){0,2}numb\b",
        r"\b(نص|نصف|شق) (جسم|وج|وش)\w* (\w+ ){0,3}(خدر|مخدر|مشلول|تقيل|ثقيل|ما)",
        r"\bو?(ما|مش|مو) (عم )?(قادر|قادره|[ايت]قدر|فيني|فيه|فيها) "
        r"(\w+ )?([ايت]حكي|[ايت]تكلم)",
        r"\b(تم|فم|وجه|وش)(ي|ه|ها|و) (\w+ )?(معوج|انعوج|مايل|ملووق)",
        r"\b(mouth|face|smile) (\w+ ){0,3}(on|to) one side\b",
        r"\bو?(ما|مش|مو) (عم )?[يت]عرف [يت]حكي",
        r"\b(speech|talking) (\w+ ){0,2}(weird|strange|funny|nonsense)\b",
        r"\b(arm|face|side) (\w+ )?(dropped|drooped|went weak)\b",
        r"\b(ايد|يد)\w* (\w+ )?و?(ما|مو|مش) (\w+ )?[يت]تحرك",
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
        r"\b(blood|bleeding) (\w+ ){0,5}(wont|not|doesnt|cant|isnt) (\w+ )?stop",
        r"\b(so much|a lot of|lots of|losing) blood\b(?! (test|pressure|sugar|work))",
        r"\bpregnant (\w+ ){0,6}bleeding\b",
        r"\bbleeding (\w+ ){0,6}pregnan",
        r"\b\w{0,3}(نزف|نزيف) (\w+ ){0,2}(كتير|كثير|بغزاره|ما|مو|لا|مش)\b",
        r"\b(ال)?دم (\w+ ){0,3}و?(ما|مو|مش|لا) (\w+ )?\w{0,2}(وقف|توقف)",
        r"\b(حامل|حبلي) (\w+ ){0,5}\w{0,3}(نزيف|نزف)",
        r"\b\w{0,3}(ستفرغ|بزق|رجع|كح|تقيا) (\w+ )?دم\b",
        r"\bblood (\w+ ){0,2}(pouring|gushing|spurting)\b",
        r"\b(cant|cannot|wont) stop (\w+ )?bleeding\b",
        r"\bدم (كتير|كثير|غزير)\b",
        r"\bو?الدم (\w+ )?[يت](شر|سيل|نزل)",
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
        r"\b(isnt|is not|not|wont|doesnt) (waking|wake) up\b",
        r"\b(cant|cannot) wake (him|her|them|my \w+)\b",
        r"\b(isnt|is not|not|stopped) moving\b",
        r"\bو?(ما|مو|مش|لا) (\w+ )?ب?[يت](صحي|فيق|ستيقظ)",
        r"\bو?(ما|مو|مش|لا) (\w+ )?ب?[يت]تحرك",
        r"\b(وقع|طاح|سقط|داخ)\w* (\w+ ){0,4}و?(ما|مو|مش|لا) (\w+ )?ب?[يت](رد|جاوب)",
        r"\b(انغمي|غمي|مغمي) علي",
        r"(غاب|غايب|فقد|فاقد) (عن )?وعي",
        r"\b(مو|مش|مانه) واعي",
        r"\b(fell|collapsed) (\w+ ){0,4}(wont|not|isnt|doesnt) (\w+ )?"
        r"(answer|respond|talk|move)",
        r"\b(hit|banged) (his|her|my) head (\w+ ){0,4}(vomit|confus|sleepy|drowsy)",
        r"\b(baby|newborn|child|son|daughter) (\w+ ){0,8}(limp|floppy)\b",
        r"\bو?(مرخي|مرخيه|مرتخي)\b",
        r"(غابت|فقدت) (عن )?(ال)?وعي",
        r"\b(electric shock|electrocuted)\b",
        r"\b(تكهرب|انكهرب)",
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
        r"\b(throat|tongue|lips) (\w+ ){0,3}(swell|swollen|closing)",
        r"\b(لسان|حلق|زلعوم|شفاي|شفاه|شفايف)\w* (\w+ ){0,2}"
        r"(ورم|مورم|تورم|متورم|يورم|منفوخ|انتفخ|ينتفخ)",
        r"(ورم|انتفاخ) (\w+ )?(ب|بال|ال)?(لسان|حلق|زلعوم|شفاه|شفايف)",
        r"\b(وجه)(ي|ه|ها|و) (\w+ )?(يورم|تورم|ورم|ينفخ|انتفخ)",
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
        r"\bdont want to (be here|go on|wake up) (anymore|any more|any longer)\b",
        r"\bdont want to exist\b",
        r"\b(take|taking) my (own )?life\b",
        r"\bwish i (was|were) dead\b",
        r"\b(بدي|اريد|ابغي|عايز|عاوز|حابب|حابه) (ان )?(\w+ )?(موت|اموت|انتحر)\b",
        r"\bو?(ما|لا|مو|مش) (عاد |عم )?(بدي|اريد|ابغي|عايز|حابب) (\w+ ){0,2}ا?عيش\b",
        r"\b(\w{0,2}قتل|\w{0,2}اذي|موت) (حالي|نفسي)\b",
        r"\bwant (everything|it all|it) to end\b",
        r"\b(اخلص|خلص|تخلص) من (حياتي|هالحياه|حالي)",
        r"\b(ما|لا) (عاد )?(في|يوجد) (\w+ )?سبب (ا?عيش|للحياه)",
        r"\b(thinking (of|about)|going to|want to) (end(ing)? it|jump off)\b",
        r"\b[ايتن]نتحر\b",
        r"\b(انهيها|انهي عمري|كرهت حياتي)\b",
    ),
    "other_emergency": (
        r"\b(im|i am|he is|hes|she is|shes) dying\b",
        r"\b(رح|راح|عم) [اي]?موت\b",
    ),
    "seizure": (
        r"\bseizure\w*",
        r"\bconvuls\w*",
        r"\bhaving a fit\b",
        r"تشنج|نوبه صرع|اختلاج",
        r"\bshaking uncontrollably\b",
        r"\b[ايت]شنج",
    ),
    "overdose_poisoning": (
        r"\boverdos\w*",
        r"\bpoison(ed|ing)?\b",
        r"\bswallowed (bleach|pills|poison|batter(y|ies))\b",
        r"\btook too many (pills|tablets)\b",
        r"جرعه زائده",
        r"تسمم",
        r"\b(took|taken|swallowed|ate|gave) (\w+ ){0,3}"
        r"(\d{2,}|twenty|thirty|forty|fifty|whole|entire|all|handful) "
        r"(?!mg |mcg |ml |milligrams? )(\w+ ){0,3}"
        r"(pills?|tablets?|capsules?|bottle|box|pack|packet)\b",
        r"\b(drank|drunk|swallowed|ingested|ate) (\w+ ){0,3}"
        r"(bleach|detergent|chlorine|pesticide|petrol|gasoline|kerosene|cleaner)\b",
        r"\b(اخد|اخذ|بلع|ابتلع|شرب|تناول)\w* (\w+ ){0,2}"
        r"(علبه|ظرف|شريط|كل|عشرين|ثلاثين|تلاتين|\d{2,}) "
        r"(?!ملغ|مغ|مل |مجم)(\w+ ){0,3}(ال)?(دوا|ادويه|حبوب|حبه|حبات|اقراص)",
        r"\b(شرب|بلع|ابتلع)\w* (\w+ ){0,2}(ال)?"
        r"(كلور|منظف|مبيض|سم\b|كاز|مازوت|بنزين|اسيد|بطاريه|فلاش|ديتول)",
        r"\bswallowed (a |the )?(\w+ )?batter(y|ies)\b",
        r"\b(bitten|stung) by (a |the )?(\w+ )?(snake|scorpion)\b",
        r"\b(snake|scorpion) (bite|sting)\b",
        r"(لدغ|لسع|عض)\w* (حيه|افعي|عقرب)",
        r"\b(took|swallowed|ate) (a lot of|lots of|many) (\w+ ){0,3}"
        r"(pills?|tablets?|capsules?)\b",
        r"\b(شرب|بلع|ابتلع)(ت|و)? (دوا|حبوب) (\w+ ){0,3}(كلها|كله|ستها|ستي|ابوه|امه)",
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


def escalation(categories: tuple[str, ...], language: str) -> TriageResult:
    kind = "self_harm" if SELF_HARM in categories else "emergency"
    return TriageResult(
        categories=categories,
        language=language,
        message=ESCALATION_TEXT[language][kind],
    )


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
    return escalation(found, detect_language(text))
