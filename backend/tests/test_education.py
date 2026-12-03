import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.modules.education.models import Course, Lecture, Question
from app.modules.education.service import grade
from app.scripts.seed import seed_education
from tests.conftest import MakeUser
from tests.education_helpers import (
    ATTEMPTS,
    COURSES,
    QUESTIONS,
    QUIZZES,
    World,
    lectures_url,
    question_body,
    review_url,
    submit_url,
)
from tests.helpers import audit_rows, login

A, B, C = (uuid.UUID(int=n) for n in (1, 2, 3))


@pytest.mark.parametrize(
    ("answers", "score"),
    [
        ({}, 0),
        ({A: 0}, 1),
        ({A: 0, B: 3, C: 5}, 3),
        ({A: 1, B: 2, C: 4}, 0),
        ({A: 0, B: 3, C: 4}, 2),
        ({uuid.UUID(int=9): 0}, 0),
    ],
)
def test_grade(answers: dict[uuid.UUID, int], score: int) -> None:
    marks = grade({A: 0, B: 3, C: 5}, answers)
    assert list(marks) == [A, B, C]
    assert sum(marks.values()) == score


@pytest.fixture
def world(client: TestClient, engine: Engine, make_user: MakeUser) -> World:
    return World(client, engine, make_user)


def right_answers(world: World, quiz: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "question_id": q["id"],
            "option_index": world.question(q["id"]).correct_index,
        }
        for q in quiz["questions"]
    ]


def test_seed_counts_and_idempotence(engine: Engine) -> None:
    with Session(engine) as session:
        seed_education(session)
        assert seed_education(session) == 0
        for model, expected in ((Course, 2), (Lecture, 6), (Question, 30)):
            count = session.scalar(select(func.count()).select_from(model))
            assert count == expected
        statuses = set(session.scalars(select(Question.review_status)))
        assert statuses == {"draft", "reviewed", "published"}
        assert all(q.is_synthetic for q in session.scalars(select(Question)))


def test_courses_and_lectures(client: TestClient, world: World) -> None:
    login(client, world.student)
    assert len(client.get(COURSES).json()) == 2
    lectures = client.get(lectures_url(world.course_id)).json()
    assert [x["position"] for x in lectures] == [1, 2, 3]
    assert all(x["source"] and x["is_synthetic"] for x in lectures)
    assert client.get(lectures_url(str(uuid.uuid4()))).status_code == 404


def test_quiz_serves_published_only_without_answers(world: World) -> None:
    quiz = world.start(count=20)
    assert len(quiz["questions"]) == 10  # 15 in the course, 10 published
    for q in quiz["questions"]:
        assert set(q) == {"id", "text", "options", "source", "is_synthetic"}
        assert world.question(q["id"]).review_status == "published"


def test_difficulty_filter(world: World) -> None:
    quiz = world.start(count=20, difficulty=3)
    assert quiz["questions"]
    assert {world.question(q["id"]).difficulty for q in quiz["questions"]} == {3}


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"count": 0}, 400),
        ({"count": 1}, 201),
        ({"count": 20}, 201),
        ({"count": 21}, 400),
        ({"difficulty": 0}, 400),
        ({"difficulty": 4}, 400),
        ({"course_id": str(uuid.UUID(int=7))}, 404),
    ],
)
def test_quiz_input_boundaries(
    client: TestClient, world: World, changes: dict[str, Any], status: int
) -> None:
    login(client, world.student)
    body = {"course_id": world.course_id, "count": 5} | changes
    assert client.post(QUIZZES, json=body).status_code == status


def test_submit_scores_once(client: TestClient, world: World) -> None:
    quiz = world.start()
    answers = right_answers(world, quiz)
    answers[0]["option_index"] = (answers[0]["option_index"] + 1) % 4
    del answers[1]  # unanswered counts as wrong
    url = submit_url(quiz["attempt_id"])
    result = client.post(url, json={"answers": answers}).json()
    assert (result["score"], result["total"]) == (3, 5)
    assert [r["correct"] for r in result["results"]] == [False, False] + [True] * 3
    assert all(r["source"] and r["explanation"] for r in result["results"])

    again = client.post(url, json={"answers": right_answers(world, quiz)})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "ALREADY_SUBMITTED"
    history = client.get(ATTEMPTS).json()
    assert [(h["score"], h["total"]) for h in history] == [(3, 5)]


@pytest.mark.parametrize("bad", ["foreign", "duplicate", "option", "negative"])
def test_bad_answers_are_rejected_and_attempt_stays_open(
    client: TestClient, world: World, bad: str
) -> None:
    quiz = world.start()
    good = right_answers(world, quiz)
    first = good[0]
    wrong = {
        "foreign": [{"question_id": str(uuid.uuid4()), "option_index": 0}],
        "duplicate": [first, first],
        "option": [first | {"option_index": 4}],
        "negative": [first | {"option_index": -1}],
    }[bad]
    url = submit_url(quiz["attempt_id"])
    assert client.post(url, json={"answers": wrong}).status_code == 400
    assert client.post(url, json={"answers": good}).json()["score"] == 5


def test_another_student_gets_404_and_sees_no_history(
    client: TestClient, world: World, make_user: MakeUser
) -> None:
    quiz = world.start()
    login(client, make_user("student", "other@test.example"))
    response = client.post(submit_url(quiz["attempt_id"]), json={"answers": []})
    assert response.status_code == 404
    assert client.get(ATTEMPTS).json() == []
    missing = client.post(submit_url(str(uuid.uuid4())), json={"answers": []})
    assert missing.json() == response.json()


def test_draft_is_served_only_after_publishing(
    client: TestClient, engine: Engine, world: World, make_user: MakeUser
) -> None:
    login(client, make_user("doctor"))
    created = client.post(QUESTIONS, json=question_body(world.course_id))
    assert created.status_code == 201
    assert created.json()["review_status"] == "draft"
    question_id = created.json()["id"]
    admin = make_user("super_admin")

    def served() -> bool:
        quiz = world.start(count=20, difficulty=2)
        return question_id in {q["id"] for q in quiz["questions"]}

    assert not served()
    for status, visible in (("reviewed", False), ("published", True)):
        login(client, admin)
        response = client.post(review_url(question_id), json={"status": status})
        assert response.json()["review_status"] == status
        assert served() is visible
    actions = [r.action for r in audit_rows(engine)]
    assert actions.count("education.question.review") == 2
    assert "education.question.create" in actions


@pytest.mark.parametrize(
    "changes",
    [
        {"options": ["only"]},
        {"options": list("abcdefg")},
        {"options": ["same", "SAME"]},
        {"options": ["a", "   "]},
        {"correct_index": 3},
        {"source": "  "},
        {"difficulty": 4},
    ],
)
def test_question_validation(
    client: TestClient, world: World, make_user: MakeUser, changes: dict[str, Any]
) -> None:
    login(client, make_user("doctor"))
    body = question_body(world.course_id, **changes)
    assert client.post(QUESTIONS, json=body).status_code == 400


def test_review_rejects_draft_and_unknown_id(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("super_admin"))
    url = review_url(str(uuid.uuid4()))
    assert client.post(url, json={"status": "draft"}).status_code == 400
    assert client.post(url, json={"status": "published"}).status_code == 404
