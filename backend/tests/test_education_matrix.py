"""Authorization matrix for the education endpoints: every role, every endpoint."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine

from app.modules.auth.roles import ALL_ROLES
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
from tests.helpers import login

ALLOWED = {
    "courses": {"student", "doctor", "super_admin"},
    "lectures": {"student", "doctor", "super_admin"},
    "start": {"student"},
    "submit": {"student"},
    "attempts": {"student"},
    "create": {"doctor", "super_admin"},
    "review": {"super_admin"},
}


def call(client: TestClient, key: str, world: World, ids: dict[str, str]) -> Response:
    calls: dict[str, Callable[[], Response]] = {
        "courses": lambda: client.get(COURSES),
        "lectures": lambda: client.get(lectures_url(world.course_id)),
        "start": lambda: client.post(
            QUIZZES, json={"course_id": world.course_id, "count": 1}
        ),
        "submit": lambda: client.post(submit_url(ids["attempt"]), json={"answers": []}),
        "attempts": lambda: client.get(ATTEMPTS),
        "create": lambda: client.post(QUESTIONS, json=question_body(world.course_id)),
        "review": lambda: client.post(
            review_url(ids["question"]), json={"status": "published"}
        ),
    }
    return calls[key]()


def setup(world: World) -> dict[str, str]:
    quiz = world.start(count=1)
    return {"attempt": quiz["attempt_id"], "question": quiz["questions"][0]["id"]}


@pytest.mark.parametrize("key", list(ALLOWED))
@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_by_endpoint_matrix(
    client: TestClient, make_user: MakeUser, engine: Engine, role: str, key: str
) -> None:
    world = World(client, engine, make_user)
    ids = setup(world)
    actor = (
        world.student
        if role == "student"
        else make_user(role, f"{role}-actor@test.example")
    )
    login(client, actor)
    response = call(client, key, world, ids)
    if role in ALLOWED[key]:
        assert response.status_code in (200, 201), (role, key, response.text)
    else:
        assert response.status_code == 403, (role, key, response.status_code)
        assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("key", list(ALLOWED))
def test_everything_requires_login(
    client: TestClient, make_user: MakeUser, engine: Engine, key: str
) -> None:
    world = World(client, engine, make_user)
    ids = setup(world)
    client.cookies.clear()
    response = call(client, key, world, ids)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
