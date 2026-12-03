import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.auth.deps import DbSession, require_roles
from app.modules.auth.models import User
from app.modules.auth.roles import Role
from app.modules.education import service
from app.modules.education.schemas import (
    AttemptOut,
    CourseOut,
    LectureOut,
    QuestionCreate,
    QuestionOut,
    QuizCreate,
    QuizOut,
    QuizResult,
    QuizSubmit,
    ReviewRequest,
)

router = APIRouter(prefix="/api/v1/education")

Reader = Annotated[
    User, Depends(require_roles(Role.STUDENT, Role.DOCTOR, Role.SUPER_ADMIN))
]
Student = Annotated[User, Depends(require_roles(Role.STUDENT))]
Author = Annotated[User, Depends(require_roles(Role.DOCTOR, Role.SUPER_ADMIN))]
Reviewer = Annotated[User, Depends(require_roles(Role.SUPER_ADMIN))]


@router.get("/courses", response_model=list[CourseOut])
def courses(user: Reader, db: DbSession) -> list[CourseOut]:
    """Allowed: student, doctor, super_admin."""
    return service.list_courses(db)


@router.get("/courses/{course_id}/lectures", response_model=list[LectureOut])
def lectures(course_id: uuid.UUID, user: Reader, db: DbSession) -> list[LectureOut]:
    """Allowed: student, doctor, super_admin."""
    return service.list_lectures(db, course_id)


@router.post("/quizzes", response_model=QuizOut, status_code=201)
def start_quiz(payload: QuizCreate, student: Student, db: DbSession) -> QuizOut:
    """Allowed: student. Published questions only, without answers."""
    return service.start_quiz(db, student, payload)


@router.post("/quizzes/{attempt_id}/submit", response_model=QuizResult)
def submit_quiz(
    attempt_id: uuid.UUID, payload: QuizSubmit, student: Student, db: DbSession
) -> QuizResult:
    """Allowed: the student who started the attempt, once."""
    return service.submit_quiz(db, student, attempt_id, payload.answers)


@router.get("/attempts", response_model=list[AttemptOut])
def my_attempts(student: Student, db: DbSession) -> list[AttemptOut]:
    """Allowed: student (own history only)."""
    return service.list_attempts(db, student)


@router.post("/questions", response_model=QuestionOut, status_code=201)
def create_question(
    payload: QuestionCreate, author: Author, db: DbSession
) -> QuestionOut:
    """Allowed: doctor, super_admin. Always created as draft."""
    return service.create_question(db, author, payload)


@router.post("/questions/{question_id}/review", response_model=QuestionOut)
def review_question(
    question_id: uuid.UUID, payload: ReviewRequest, admin: Reviewer, db: DbSession
) -> QuestionOut:
    """Allowed: super_admin. Sets reviewed or published."""
    return service.review_question(db, admin, question_id, payload.status)
