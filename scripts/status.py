#!/usr/bin/env python3
"""Show progress against handoff/MASTER_PLAN.md (section 7) plus a short git summary.

python3 scripts/status.py             full report (paste it to Claude)
python3 scripts/status.py --summary   Markdown only (used by CI)
"""

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "handoff" / "MASTER_PLAN.md"
SECTION = "## 7. "

HEADING = re.compile(r"^#{2,3} (?P<title>.+)$")
TASK = re.compile(r"^- \[(?P<done>[ xX])\] (?P<text>.+)$")
LANE = re.compile(r"\((?P<lane>Both|[ABC](?:\+[ABC])?)[ ,]")
BAD_BOX = re.compile(r"^- \[(?![ xX]\])[^\]]*\]")


class Section:
    def __init__(self, title: str) -> None:
        self.title = title
        self.tasks: list[tuple[bool, str, str]] = []  # done, owner, text

    @property
    def done(self) -> int:
        return sum(1 for t in self.tasks if t[0])


def batch_lines() -> list[tuple[int, str]]:
    """The numbered lines of the batches section only."""
    lines = list(enumerate(PLAN.read_text(encoding="utf-8").splitlines(), start=1))
    starts = [i for i, (_, line) in enumerate(lines) if line.startswith(SECTION)]
    if not starts:
        sys.exit(f"No section starting with {SECTION!r} in {PLAN.name}")
    rest = lines[starts[0] + 1 :]
    for i, (_, line) in enumerate(rest):
        if line.startswith("## "):
            return rest[:i]
    return rest


def bad_checkboxes() -> list[int]:
    """Line numbers whose checkbox is not exactly "[ ]" or "[x]"."""
    return [n for n, line in batch_lines() if BAD_BOX.match(line)]


def parse_plan() -> list[Section]:
    sections: list[Section] = []
    current: Section | None = None
    for _, line in batch_lines():
        heading = HEADING.match(line)
        if heading:
            current = Section(heading["title"].strip())
            sections.append(current)
            continue
        task = TASK.match(line)
        if task and current is not None:
            lane = LANE.search(task["text"])
            current.tasks.append(
                (
                    task["done"].lower() == "x",
                    lane["lane"] if lane else "-",
                    task["text"],
                )
            )
    return [s for s in sections if s.tasks]


def bar(done: int, total: int, width: int = 20) -> str:
    filled = round(width * done / total) if total else 0
    return "#" * filled + "-" * (width - filled)


def git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args], capture_output=True, text=True, cwd=ROOT, check=False
        )
    except FileNotFoundError:
        return ""
    return result.stdout.strip()


def warning() -> str:
    bad = bad_checkboxes()
    if not bad:
        return ""
    lines = ", ".join(str(n) for n in bad)
    return (
        f"WARNING: {len(bad)} checkbox(es) in MASTER_PLAN.md are not written as "
        f"'[ ]' or '[x]' (GitHub and this script ignore them): lines {lines}"
    )


def summary(sections: list[Section]) -> str:
    total = sum(len(s.tasks) for s in sections)
    done = sum(s.done for s in sections)
    pct = round(100 * done / total) if total else 0
    lines = [
        f"### Plan progress: {done}/{total} tasks ({pct}%)",
        "",
        "| Section | Done |",
        "|---|---|",
    ]
    for s in sections:
        lines.append(f"| {s.title} | {s.done}/{len(s.tasks)} |")
    if warning():
        lines += ["", f"**{warning()}**"]
    return "\n".join(lines)


def report(sections: list[Section]) -> str:
    today = date.today()
    total = sum(len(s.tasks) for s in sections)
    done = sum(s.done for s in sections)
    pct = round(100 * done / total) if total else 0
    out = [
        f"PLAN STATUS  {today:%a %d %b %Y}",
        f"Overall: {done}/{total} tasks ({pct}%)  [{bar(done, total)}]",
        "",
    ]
    width = max(len(s.title) for s in sections) + 2
    for s in sections:
        out.append(f"{s.title:<{width}} {s.done}/{len(s.tasks)}")

    owners: dict[str, list[int]] = {}
    for s in sections:
        for is_done, owner, _ in s.tasks:
            counts = owners.setdefault(owner, [0, 0])
            counts[1] += 1
            counts[0] += int(is_done)
    people = ", ".join(f"{o} {d}/{t}" for o, (d, t) in owners.items())
    out += ["", f"By lane: {people}"]

    pending = [s for s in sections if s.done < len(s.tasks)]
    if pending:
        out += ["", f"Next up ({pending[0].title}):"]
        for is_done, owner, text in pending[0].tasks:
            if not is_done:
                out.append(f"  - [{owner}] {text[:100]}")

    branch = git("branch", "--show-current") or "(unknown)"
    dirty = len([ln for ln in git("status", "--porcelain").splitlines() if ln])
    remotes = [
        b.strip()
        for b in git("branch", "-r").splitlines()
        if "->" not in b and b.strip() != "origin/main"
    ]
    if warning():
        out += ["", warning()]
    out += ["", f"GIT: branch {branch}, {dirty} uncommitted file(s)"]
    out.append("Last commits on main:")
    log = git(
        "log", "origin/main", "-5", "--pretty=format:%h %ad %an: %s", "--date=short"
    )
    out += [f"  {ln}" for ln in log.splitlines()]
    out.append(f"Other remote branches: {len(remotes)} (delete merged ones)")
    return "\n".join(out)


def main() -> None:
    if not PLAN.exists():
        sys.exit("handoff/MASTER_PLAN.md not found")
    sections = parse_plan()
    print(summary(sections) if "--summary" in sys.argv else report(sections))


if __name__ == "__main__":
    main()
