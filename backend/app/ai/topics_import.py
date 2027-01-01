"""Turn the MedlinePlus health topics file into app/ai/data/health_topics.json.

The topic summaries are public domain (https://medlineplus.gov/copyright.html).
Their encyclopedia and drug pages are not: never import those.

How: download the "Health Topic XML" from https://medlineplus.gov/xml.html, then
    cd backend && uv run python -m app.ai.topics_import mplus_topics_2026-12-31.xml
Run scripts/assistant_eval.py afterwards, and look at the changes before a commit.
"""

import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any

from app.ai.health_topics import TOPICS_PATH

SOURCE = "MedlinePlus, National Library of Medicine"
_FILE_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})\.xml$")


def _plain(markup: str) -> str:
    text = " ".join(markup.split())
    text = re.sub(r"<li[^>]*>", "\n- ", text)
    text = re.sub(r"</t[dh]>", "; ", text)
    text = re.sub(r"<br ?/?>|</?(?:p|tr|ul|ol|table|h\d)[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line not in ("", "-"))


def _names(topic: ET.Element) -> list[str]:
    found = [
        " ".join((child.text or "").split())
        for tag in ("also-called", "see-reference")
        for child in topic.findall(tag)
    ]
    return list(dict.fromkeys(name for name in found if name))


def _arabic_page(topic: ET.Element) -> str | None:
    for link in topic.findall("other-language"):
        if (link.text or "").strip() == "Arabic":
            return link.get("url")
    return None


def read_topics(root: ET.Element) -> list[dict[str, Any]]:
    topics = []
    for topic in root.findall("health-topic"):
        text = _plain(topic.findtext("full-summary") or "")
        if topic.get("language") != "English" or not text:
            continue
        topics.append(
            {
                "id": topic.get("id"),
                "title": " ".join((topic.get("title") or "").split()),
                "names": _names(topic),
                "url": topic.get("url"),
                "url_ar": _arabic_page(topic),
                "text": text,
            }
        )
    return topics


def main(path: Path) -> None:
    file_date = _FILE_DATE.search(path.name)
    if file_date is None:
        sys.exit("Keep the name of the file: it holds the date of the topics.")
    about = {
        "source": SOURCE,
        "license": "Public domain (health topic summaries)",
        "license_url": "https://medlineplus.gov/copyright.html",
        "published": file_date.group(1),
        "retrieved": date.today().isoformat(),
        "status": "unverified",
        "reviewed_by": None,
    }
    topics = read_topics(ET.parse(path).getroot())
    head = json.dumps(about, ensure_ascii=False, indent=2)[:-2]
    # One topic on each line, so a later update shows which topics changed.
    lines = ",\n".join(json.dumps(topic, ensure_ascii=False) for topic in topics)
    TOPICS_PATH.write_text(f'{head},\n  "topics": [\n{lines}\n]}}\n', "utf-8")
    print(f"{len(topics)} topics")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
