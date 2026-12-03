import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

NOTICE = "Study material only, not medical advice."


def _text(max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


OptionText = Annotated[str, _text(300)]


class CourseOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    is_synthetic: bool
    notice: str = NOTICE


class LectureOut(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    position: int
    title: str
    content: str
    source: str
    is_synthetic: bool
    notice: str = NOTICE


class QuizCreate(BaseModel):
    course_id: uuid.UUID
    count: int = Field(ge=1, le=20)
    difficulty: int | None = Field(default=None, ge=1, le=3)


class ServedQuestion(BaseModel):
    """Never add the correct answer or the explanation here."""

    id: uuid.UUID
    text: str
    options: list[str]
    source: str
    is_synthetic: bool


class QuizOut(BaseModel):
    attempt_id: uuid.UUID
    questions: list[ServedQuestion]
    notice: str = NOTICE


class Answer(BaseModel):
    question_id: uuid.UUID
    option_index: int = Field(ge=0, le=5)


class QuizSubmit(BaseModel):
    answers: list[Answer] = Field(max_length=20)


class QuestionResult(BaseModel):
    question_id: uuid.UUID
    correct: bool
    correct_index: int
    explanation: str
    source: str


class QuizResult(BaseModel):
    score: int
    total: int
    results: list[QuestionResult]
    notice: str = NOTICE


class AttemptOut(BaseModel):
    attempt_id: uuid.UUID
    course_id: uuid.UUID
    course_title: str
    started_at: datetime
    submitted_at: datetime | None
    score: int | None
    total: int


class QuestionCreate(BaseModel):
    course_id: uuid.UUID
    text: Annotated[str, _text(1000)]
    options: list[OptionText] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0, le=5)
    explanation: Annotated[str, _text(2000)]
    source: Annotated[str, _text(200)]
    difficulty: int = Field(ge=1, le=3)

    @model_validator(mode="after")
    def _check_options(self) -> Self:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index does not match any option")
        if len({o.casefold() for o in self.options}) != len(self.options):
            raise ValueError("options must be different from each other")
        return self


class ReviewRequest(BaseModel):
    status: Literal["reviewed", "published"]


class QuestionOut(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    text: str
    options: list[str]
    correct_index: int
    explanation: str
    source: str
    difficulty: int
    review_status: Literal["draft", "reviewed", "published"]
    is_synthetic: bool
