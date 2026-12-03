"""Courses, lectures, question bank and quizzes.

Rules:
- Only published questions are ever served in a quiz.
- The answer and explanation leave the server only after submission.
- The score is computed here. An unanswered question counts as wrong.
- An attempt is submitted once, by its owner. Anyone else gets 404.
"""

import random
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.education.models import Course, Lecture, Question, QuizAttempt
from app.modules.education.schemas import (
    Answer,
    AttemptOut,
    CourseOut,
    LectureOut,
    QuestionCreate,
    QuestionOut,
    QuestionResult,
    QuizCreate,
    QuizOut,
    QuizResult,
    ServedQuestion,
)

HISTORY_LIMIT = 100


def grade(
    correct: dict[uuid.UUID, int], answers: dict[uuid.UUID, int]
) -> dict[uuid.UUID, bool]:
    """One entry per served question; a missing answer is wrong."""
    return {qid: answers.get(qid) == index for qid, index in correct.items()}


def _course(db: Session, course_id: uuid.UUID) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise AppError(404, "NOT_FOUND", "Course not found.")
    return course


def list_courses(db: Session) -> list[CourseOut]:
    courses = db.scalars(select(Course).order_by(Course.title)).all()
    return [CourseOut.model_validate(c, from_attributes=True) for c in courses]


def list_lectures(db: Session, course_id: uuid.UUID) -> list[LectureOut]:
    _course(db, course_id)
    lectures = db.scalars(
        select(Lecture).where(Lecture.course_id == course_id).order_by(Lecture.position)
    ).all()
    return [LectureOut.model_validate(x, from_attributes=True) for x in lectures]


def start_quiz(db: Session, student: User, data: QuizCreate) -> QuizOut:
    """Serves up to `count` questions; fewer if the bank has fewer."""
    _course(db, data.course_id)
    query = select(Question).where(
        Question.course_id == data.course_id, Question.review_status == "published"
    )
    if data.difficulty is not None:
        query = query.where(Question.difficulty == data.difficulty)
    pool = list(db.scalars(query))
    if not pool:
        raise AppError(409, "NO_QUESTIONS", "No published questions match.")
    chosen = random.sample(pool, min(data.count, len(pool)))
    attempt = QuizAttempt(
        id=uuid.uuid4(),
        user_id=student.id,
        course_id=data.course_id,
        question_ids=[str(q.id) for q in chosen],
        started_at=utcnow(),
        is_synthetic=student.is_synthetic,
    )
    db.add(attempt)
    db.commit()
    return QuizOut(
        attempt_id=attempt.id,
        questions=[
            ServedQuestion.model_validate(q, from_attributes=True) for q in chosen
        ],
    )


def _check_answers(
    answers: list[Answer], served: dict[uuid.UUID, Question]
) -> dict[uuid.UUID, int]:
    picked: dict[uuid.UUID, int] = {}
    for answer in answers:
        question = served.get(answer.question_id)
        if question is None:
            raise AppError(400, "VALIDATION_ERROR", "Question is not in this quiz.")
        if answer.question_id in picked:
            raise AppError(400, "VALIDATION_ERROR", "A question is answered twice.")
        if answer.option_index >= len(question.options):
            raise AppError(400, "VALIDATION_ERROR", "No such option.")
        picked[answer.question_id] = answer.option_index
    return picked


def submit_quiz(
    db: Session, student: User, attempt_id: uuid.UUID, answers: list[Answer]
) -> QuizResult:
    attempt = db.get(QuizAttempt, attempt_id)
    if attempt is None or attempt.user_id != student.id:
        raise AppError(404, "NOT_FOUND", "Quiz attempt not found.")
    already = AppError(409, "ALREADY_SUBMITTED", "This quiz was already submitted.")
    if attempt.submitted_at is not None:
        raise already
    ids = [uuid.UUID(x) for x in attempt.question_ids]
    rows = db.scalars(select(Question).where(Question.id.in_(ids)))
    found = {q.id: q for q in rows}
    served = {qid: found[qid] for qid in ids if qid in found}
    picked = _check_answers(answers, served)
    marks = grade({qid: q.correct_index for qid, q in served.items()}, picked)
    score = sum(marks.values())
    # Conditional update so two simultaneous submissions cannot both succeed.
    claimed = db.execute(
        update(QuizAttempt)
        .where(QuizAttempt.id == attempt.id, QuizAttempt.submitted_at.is_(None))
        .values(
            submitted_at=utcnow(),
            score=score,
            answers=[
                {"question_id": str(qid), "option_index": index}
                for qid, index in picked.items()
            ],
        )
        .returning(QuizAttempt.id)
    ).first()
    if claimed is None:
        db.rollback()
        raise already
    db.commit()
    return QuizResult(
        score=score,
        total=len(served),
        results=[
            QuestionResult(
                question_id=qid,
                correct=marks[qid],
                correct_index=q.correct_index,
                explanation=q.explanation,
                source=q.source,
            )
            for qid, q in served.items()
        ],
    )


def list_attempts(db: Session, student: User) -> list[AttemptOut]:
    rows = db.execute(
        select(QuizAttempt, Course.title)
        .join(Course, Course.id == QuizAttempt.course_id)
        .where(QuizAttempt.user_id == student.id)
        .order_by(QuizAttempt.started_at.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    return [
        AttemptOut(
            attempt_id=a.id,
            course_id=a.course_id,
            course_title=title,
            started_at=a.started_at,
            submitted_at=a.submitted_at,
            score=a.score,
            total=len(a.question_ids),
        )
        for a, title in rows
    ]


def _audit(db: Session, actor: User, action: str, question: Question) -> None:
    audit.log(
        db,
        actor_id=actor.id,
        action=action,
        resource_type="question",
        resource_id=question.id,
        detail=question.review_status,
    )


def create_question(db: Session, actor: User, data: QuestionCreate) -> QuestionOut:
    _course(db, data.course_id)
    question = Question(
        id=uuid.uuid4(),
        review_status="draft",
        is_synthetic=actor.is_synthetic,
        **data.model_dump(),
    )
    db.add(question)
    _audit(db, actor, "education.question.create", question)
    db.commit()
    return QuestionOut.model_validate(question, from_attributes=True)


def review_question(
    db: Session, actor: User, question_id: uuid.UUID, status: str
) -> QuestionOut:
    question = db.get(Question, question_id)
    if question is None:
        raise AppError(404, "NOT_FOUND", "Question not found.")
    question.review_status = status
    _audit(db, actor, "education.question.review", question)
    db.commit()
    return QuestionOut.model_validate(question, from_attributes=True)
