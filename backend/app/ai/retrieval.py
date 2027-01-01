"""Keyword retrieval over a small synthetic corpus, for the mock provider.

It lets the app and its tests run with no AI key and no network. A real provider
answers from the MedlinePlus topics instead (health_topics.py).
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

from app.ai.text import has_arabic, normalize

CORPUS_PATH = Path(__file__).parent / "data" / "corpus.json"


class Reference(BaseModel):
    id: str
    title_en: str
    title_ar: str
    text_en: str
    text_ar: str
    source: str
    url: str | None = None
    url_ar: str | None = None
    verified: bool
    is_synthetic: bool
    keywords: list[str]

    def title(self, language: str) -> str:
        return self.title_ar if language == "ar" else self.title_en

    def text(self, language: str) -> str:
        return self.text_ar if language == "ar" else self.text_en

    def link(self, language: str) -> str | None:
        """The page to read more: in Arabic when the source has one."""
        return (self.url_ar or self.url) if language == "ar" else self.url


@lru_cache(maxsize=1)
def load_corpus() -> tuple[Reference, ...]:
    raw = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    return tuple(Reference(**item) for item in raw)


def _score(entry: Reference, question: str) -> int:
    padded = f" {question} "
    score = 0
    for keyword in entry.keywords:
        key = normalize(keyword)
        if not key:
            continue
        if has_arabic(key):
            # Arabic prefixes (al-, wa-, bi-) glue to words, so match substrings.
            hit = key in question
        else:
            hit = re.search(rf"(?<!\w){re.escape(key)}(?!\w)", padded) is not None
        if hit:
            score += 1
    return score


def retrieve(
    question: str, k: int = 3, corpus: tuple[Reference, ...] | None = None
) -> list[Reference]:
    """Return up to k references that match the question, best first."""
    entries = corpus if corpus is not None else load_corpus()
    normalized = normalize(question)
    scored = [(entry, _score(entry, normalized)) for entry in entries]
    hits = [(entry, s) for entry, s in scored if s > 0]
    hits.sort(key=lambda pair: (-pair[1], pair[0].id))
    return [entry for entry, _ in hits[:k]]
