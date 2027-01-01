"""The MedlinePlus topics: the data file, the import and the search."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.ai import health_topics, topics_import
from app.ai.assistant import build_messages

GOLDEN = Path(__file__).parent / "golden" / "retrieval_questions.json"

TOPIC_XML = """<health-topics>
<health-topic title="Ear&#160;Ache" url="https://medlineplus.gov/ear.html" id="7"
 language="English" date-created="01/02/2003">
<also-called>Otalgia</also-called>
<see-reference>Sore ear</see-reference>
<full-summary>&lt;h3&gt;What is it?&lt;/h3&gt; &lt;p&gt;An ache in the
 &lt;a href="x"&gt;ear&lt;/a&gt; &amp;amp; jaw.&lt;/p&gt;&lt;ul&gt;
&lt;li&gt;One&lt;/li&gt;
&lt;li&gt;Two&lt;/li&gt;&lt;/ul&gt;</full-summary>
<other-language vernacular-name="x"
 url="https://medlineplus.gov/languages/ear.html#Arabic">Arabic</other-language>
</health-topic>
<health-topic title="Dolor" url="https://medlineplus.gov/spanish/d.html" id="8"
 language="Spanish"><full-summary>Hola</full-summary></health-topic>
</health-topics>"""


def test_import_keeps_english_topics_as_plain_text() -> None:
    topics = topics_import.read_topics(ET.fromstring(TOPIC_XML))
    assert topics == [
        {
            "id": "7",
            "title": "Ear Ache",
            "names": ["Otalgia", "Sore ear"],
            "url": "https://medlineplus.gov/ear.html",
            "url_ar": "https://medlineplus.gov/languages/ear.html#Arabic",
            "text": "What is it?\nAn ache in the ear & jaw.\n- One\n- Two",
        }
    ]


def test_the_file_says_where_it_comes_from_and_that_nobody_checked_it() -> None:
    data = json.loads(health_topics.TOPICS_PATH.read_text("utf-8"))
    assert data["source"] == "MedlinePlus, National Library of Medicine"
    assert data["license"] and data["license_url"].startswith("https://")
    assert data["published"] and data["retrieved"]
    assert data["status"] == "unverified"
    assert data["reviewed_by"] is None


def test_every_topic_has_a_text_and_a_medlineplus_address() -> None:
    topics = health_topics.load_topics()
    assert len(topics) > 900
    assert len({topic.id for topic in topics}) == len(topics)
    for topic in topics:
        assert topic.text_en and "<" not in topic.title_en
        assert topic.verified is False
        assert topic.is_synthetic is False
        for url in filter(None, (topic.url, topic.url_ar)):
            assert url.startswith("https://medlineplus.gov/")


@pytest.mark.parametrize(
    ("terms", "title"),
    [
        (["high blood pressure"], "High Blood Pressure"),
        (["hypertension"], "High Blood Pressure"),
        (["Hemorrhoids", "constipation"], "Hemorrhoids"),
        (["Ear infection"], "Ear Infections"),
        (["H. pylori", "stomach ulcer"], "Helicobacter pylori Infections"),
    ],
)
def test_search_finds_the_topic(terms: list[str], title: str) -> None:
    assert title in [topic.title_en for topic in health_topics.search(terms)]


def test_search_returns_nothing_for_nothing() -> None:
    assert health_topics.search([]) == []
    assert health_topics.search(["the of and"]) == []
    assert health_topics.search(["zzzqqq"]) == []


def test_search_is_limited() -> None:
    assert len(health_topics.search(["cancer", "diabetes", "pain"], k=2)) == 2


def test_labelled_questions_name_real_topics() -> None:
    titles = {topic.title_en for topic in health_topics.load_topics()}
    data = json.loads(GOLDEN.read_text("utf-8"))
    for question in data["questions"] + data["held_out"]:
        assert question["topics"]
        assert set(question["topics"]) <= titles, question


def test_american_phone_numbers_never_reach_the_model() -> None:
    topics = list(health_topics.load_topics())
    sent = "\n".join(
        build_messages("q", topics[i : i + 50], "en")[1].content
        for i in range(0, len(topics), 50)
    )
    assert "911" not in sent
    assert "1-800" not in sent
    assert "your local emergency number" in sent
