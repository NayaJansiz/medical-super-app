import json

from app.ai.output_filter import check_output
from app.ai.retrieval import CORPUS_PATH, load_corpus, retrieve
from app.ai.triage import triage


def test_corpus_is_synthetic_and_unverified() -> None:
    corpus = load_corpus()
    assert len(corpus) >= 10
    assert len({entry.id for entry in corpus}) == len(corpus)
    for entry in corpus:
        assert entry.is_synthetic is True
        assert entry.verified is False
        assert entry.source


def test_corpus_text_passes_the_output_filter() -> None:
    for entry in load_corpus():
        for text in (entry.text_en, entry.text_ar):
            assert check_output(f"{text} [1]", 1).ok, entry.id


def test_corpus_text_never_triggers_triage_as_a_question() -> None:
    for entry in load_corpus():
        assert triage(entry.title_en) is None, entry.id
        assert triage(entry.title_ar) is None, entry.id


def test_corpus_file_is_valid_json_list() -> None:
    assert isinstance(json.loads(CORPUS_PATH.read_text(encoding="utf-8")), list)


def test_retrieve_english_and_arabic() -> None:
    assert retrieve("I have a headache")[0].id == "headache"
    assert retrieve("عندي صداع")[0].id == "headache"
    assert retrieve("how do I wash my hands")[0].id == "hand-washing"


def test_retrieve_returns_nothing_for_unrelated_question() -> None:
    assert retrieve("What is the capital of France?") == []
    assert retrieve("") == []


def test_retrieve_is_limited_to_k_and_ordered() -> None:
    results = retrieve("fever cold cough sleep headache sore throat", k=2)
    assert len(results) == 2
