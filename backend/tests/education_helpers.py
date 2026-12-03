import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.education.models import Course, Question
from app.scripts.seed import seed_education
from tests.conftest import MakeUser
from tests.helpers import login

BASE = "/api/v1/education"
COURSES = f"{BASE}/courses"
QUIZZES = f"{BASE}/quizzes"
ATTEMPTS = f"{BASE}/attempts"
QUESTIONS = f"{BASE}/questions"


def lectures_url(course_id: str) -> str:
    return f"{COURSES}/{course_id}/lectures"


def submit_url(attempt_id: str) -> str:
    return f"{QUIZZES}/{attempt_id}/submit"


def review_url(question_id: str) -> str:
    return f"{QUESTIONS}/{question_id}/review"


def question_body(course_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "course_id": course_id,
        "text": "Synthetic question?",
        "options": ["one", "two", "three"],
        "correct_index": 1,
        "explanation": "Synthetic explanation.",
        "source": "Synthetic source",
        "difficulty": 2,
    } | changes


class World:
    """The seeded question bank and one student."""

    def __init__(self, client: TestClient, engine: Engine, make_user: MakeUser) -> None:
        with Session(engine) as session:
            seed_education(session)
            course = session.scalars(select(Course).order_by(Course.title)).first()
            assert course is not None
            self.course_id = str(course.id)
        self.client = client
        self.engine = engine
        self.student: User = make_user("student", "student@test.example")

    def question(self, question_id: str) -> Question:
        with Session(self.engine) as session:
            row = session.get(Question, uuid.UUID(question_id))
            assert row is not None
            return row

    def start(self, **changes: Any) -> dict[str, Any]:
        """As the student. Returns the new quiz."""
        login(self.client, self.student)
        body = {"course_id": self.course_id, "count": 5} | changes
        response = self.client.post(QUIZZES, json=body)
        assert response.status_code == 201, response.text
        return dict(response.json())
