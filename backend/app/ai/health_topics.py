"""Word search over the MedlinePlus health topics (data/health_topics.json).

The texts are English. search_terms.py turns a question in any language into
English medical terms first, so plain word matching is enough: on the labelled
questions it did better than multilingual vectors (see DECISIONS.md).

No clinician has reviewed the topics for this app, so none is `verified`.
topics_import.py writes the file.
"""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.ai.retrieval import Reference

TOPICS_PATH = Path(__file__).parent / "data" / "health_topics.json"

# An earlier term says more about the question than a later one.
TERM_DECAY = 0.3
# The name of a topic counts much more than a word somewhere in its text.
TEXT_WEIGHT = 0.4
# Below this the topic only shares a common word with the question.
MIN_SCORE = 0.3

_WORD = re.compile(r"[a-z0-9]+")
_COMMON = frozenset(
    "a an and are as at be by can do for from how i in is it my of on or the to "
    "what when who with you your".split()
)
# American numbers would be wrong, and dangerous, anywhere else.
_LOCAL_NUMBERS = (
    (re.compile(r"\b911\b"), "your local emergency number"),
    (re.compile(r"\bat 1-8\d\d-\d{3}-\d{4}"), "in your country"),
)


def _words(text: str) -> list[str]:
    words = []
    for word in _WORD.findall(text.lower().replace("'", "")):
        if word in _COMMON:
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = f"{word[:-3]}y"
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return words


@dataclass(frozen=True)
class _Index:
    names: list[list[set[str]]]  # for each topic, the words of each of its names
    texts: list[Counter[str]]
    lengths: list[float]  # compared with the average text
    weights: dict[str, float]  # a rare word weighs more


def _localized(text: str) -> str:
    for pattern, replacement in _LOCAL_NUMBERS:
        text = pattern.sub(replacement, text)
    return text


@lru_cache(maxsize=1)
def load_topics() -> tuple[Reference, ...]:
    data = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    topics = []
    for raw in data["topics"]:
        text = _localized(raw["text"])
        topics.append(
            Reference.model_validate(
                {
                    "id": f"medlineplus-{raw['id']}",
                    "title_en": raw["title"],
                    "title_ar": raw["title"],
                    "text_en": text,
                    "text_ar": text,
                    "source": data["source"],
                    "url": raw["url"],
                    "url_ar": raw["url_ar"],
                    "verified": False,
                    "is_synthetic": False,
                    "keywords": raw["names"],
                }
            )
        )
    return tuple(topics)


@lru_cache(maxsize=1)
def _index() -> _Index:
    topics = load_topics()
    names = [
        [set(_words(name)) for name in (topic.title_en, *topic.keywords)]
        for topic in topics
    ]
    texts = [Counter(_words(topic.text_en)) for topic in topics]
    sizes = [sum(text.values()) for text in texts]
    average = sum(sizes) / len(sizes)
    seen: Counter[str] = Counter()
    for topic_names, text in zip(names, texts, strict=True):
        seen.update(set(text).union(*topic_names))
    total = len(topics)
    return _Index(
        names=names,
        texts=texts,
        lengths=[size / average for size in sizes],
        weights={
            word: math.log(1 + (total - count + 0.5) / (count + 0.5))
            for word, count in seen.items()
        },
    )


def _score(index: _Index, topic: int, words: set[str]) -> float:
    """How well one topic fits one term: its best name, plus its text."""
    weights = index.weights
    wanted = sum(weights[word] for word in words)
    name = max(
        2
        * sum(weights[word] for word in words & name)
        / (wanted + sum(weights[word] for word in name) or 1)
        for name in index.names[topic]
    )
    # BM25, divided by its highest possible value.
    text = index.texts[topic]
    room = 1.2 * (0.25 + 0.75 * index.lengths[topic])
    found = sum(weights[w] * text[w] / (text[w] + room) for w in words if w in text)
    return name + TEXT_WEIGHT * found / wanted


def search(terms: list[str], k: int = 3) -> list[Reference]:
    """Up to k topics for these English terms, best first."""
    index = _index()
    scores = [0.0] * len(index.names)
    for position, term in enumerate(terms):
        words = {word for word in _words(term) if word in index.weights}
        if not words:
            continue
        share = 1 / (1 + TERM_DECAY * position)
        for topic in range(len(scores)):
            scores[topic] += share * _score(index, topic, words)
    topics = load_topics()
    best = sorted(range(len(scores)), key=lambda i: (-scores[i], topics[i].id))[:k]
    return [topics[i] for i in best if scores[i] >= MIN_SCORE]
