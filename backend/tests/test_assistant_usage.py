"""R1a: daily limits on questions that reach a model."""

import os
import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, delete, select
from sqlalchemy.orm import Session

from app.ai import gateway
from app.ai.errors import AILimitReachedError
from app.ai.schemas import AIRequest, AIResponse
from app.db.base import Base
from app.modules.assistant import router as assistant_router
from app.modules.assistant import usage
from app.modules.assistant.models import AssistantUsage
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login

URL = "/api/v1/assistant/chat"
FEVER = {"question": "I have a fever"}


@pytest.fixture(autouse=True)
def live(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[AIRequest]]:
    """A live provider that always answers. Yields the requests it got."""
    asked: list[AIRequest] = []

    def complete(request: AIRequest, budget: float) -> AIResponse:
        asked.append(request)
        if request.task == "emergency_check":
            return AIResponse(text="none", provider="primary")
        if request.task == "search_terms":
            return AIResponse(text="Fever", provider="primary")
        return AIResponse(text="Rest helps [1].", provider="primary")

    monkeypatch.setattr(gateway, "_call_live", complete)
    monkeypatch.setenv("AI_PROVIDER", "live")
    assistant_router.reset_rate_limits()
    yield asked
    assistant_router.reset_rate_limits()


def ask(client: TestClient, body: dict[str, str] = FEVER) -> Any:
    response = client.post(URL, json=body)
    assert response.status_code == 200
    return response.json()


def test_one_person_cannot_use_more_than_their_share(
    client: TestClient,
    make_user: MakeUser,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    live: list[AIRequest],
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT_PER_USER", "2")
    login(client, make_user("patient"))
    assert [ask(client)["outcome"] for _ in range(3)] == [
        "answered",
        "answered",
        "limit_reached",
    ]
    # Two questions, each with an emergency check, a search and an answer.
    assert len(live) == 6
    rows = [r.detail for r in audit_rows(engine) if r.action == "assistant.chat"]
    assert rows[-1] == "limit_reached"

    login(client, make_user("doctor"))
    assert ask(client)["outcome"] == "answered"
    with Session(engine) as db:
        app = db.scalar(select(AssistantUsage).where(AssistantUsage.scope == "app"))
        # The refused question did not use up anyone's allowance.
        assert app is not None and app.questions == 3


def test_everyone_together_stops_at_the_app_limit(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT", "1")
    login(client, make_user("patient"))
    assert ask(client)["outcome"] == "answered"
    login(client, make_user("doctor"))
    body = ask(client, {"question": "عندي حمى"})
    assert body["outcome"] == "limit_reached"
    assert "الطوارئ" in body["text"]


def test_an_emergency_is_still_caught_after_the_limit(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT", "0")
    login(client, make_user("patient"))
    body = ask(client)
    assert body["outcome"] == "limit_reached"
    assert "emergency number" in body["text"]
    assert ask(client, {"question": "I have chest pain"})["outcome"] == "escalated"


def test_questions_that_reach_no_model_are_free(
    client: TestClient,
    make_user: MakeUser,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    login(client, make_user("patient"))
    ask(client, {"question": "I have chest pain"})
    monkeypatch.setenv("AI_PROVIDER", "mock")
    ask(client)
    with Session(engine) as db:
        assert db.scalars(select(AssistantUsage)).all() == []


def test_a_new_day_starts_from_zero(
    client: TestClient, make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT_PER_USER", "1")
    login(client, make_user("patient"))
    assert ask(client)["outcome"] == "answered"
    assert ask(client)["outcome"] == "limit_reached"
    tomorrow = datetime.now(UTC) + timedelta(days=1)
    monkeypatch.setattr(usage, "utcnow", lambda: tomorrow)
    assert ask(client)["outcome"] == "answered"


@pytest.mark.parametrize("value", ["many", "-1", "1.5"])
def test_an_unreadable_limit_means_no_model_calls(
    client: TestClient,
    make_user: MakeUser,
    monkeypatch: pytest.MonkeyPatch,
    live: list[AIRequest],
    value: str,
) -> None:
    monkeypatch.setenv("AI_DAILY_LIMIT", value)
    login(client, make_user("patient"))
    assert ask(client)["outcome"] == "unavailable"
    assert live == []


@pytest.mark.parametrize("database", ["sqlite", "postgres"])
def test_questions_at_the_same_moment_never_pass_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, database: str
) -> None:
    if database == "sqlite":
        url = f"sqlite:///{tmp_path / 'usage.db'}"
    else:
        url = os.getenv("TEST_POSTGRES_URL", "")
        if not url:
            pytest.skip("set TEST_POSTGRES_URL to a scratch database")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.execute(delete(AssistantUsage))
        db.commit()
    monkeypatch.setenv("AI_DAILY_LIMIT", "5")
    allowed: list[bool] = []
    start = threading.Barrier(8)

    def one() -> None:
        with Session(engine) as db:
            start.wait()
            for _ in range(2):
                try:
                    usage.count_question(db, uuid.uuid4())
                    allowed.append(True)
                except AILimitReachedError:
                    allowed.append(False)

    threads = [threading.Thread(target=one) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert (allowed.count(True), len(allowed)) == (5, 16)
    engine.dispose()
