"""Two people booking the same slot at the same moment: exactly one wins.

The in-memory test database cannot run two connections at once, so this test
uses a real database file with a thread per patient. Set TEST_POSTGRES_URL to
also run it against Postgres, for example:
    TEST_POSTGRES_URL=postgresql://user:pw@localhost/scratch uv run pytest -k race
Use an empty scratch database: the test creates and drops its own tables.
"""

import os
import threading
import uuid
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import utcnow
from app.db import models  # noqa: F401
from app.db.base import Base
from app.modules.auth.models import User
from app.modules.care import appointments
from app.modules.care.models import Appointment, AvailabilitySlot, DoctorProfile
from app.modules.records.models import PatientProfile

ROUNDS = 12
CONTENDERS = 4

BACKENDS = ["sqlite"]
if os.getenv("TEST_POSTGRES_URL"):
    BACKENDS.append("postgres")


@pytest.fixture(params=BACKENDS)
def race_engine(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Engine]:
    if request.param == "sqlite":
        engine = create_engine(
            f"sqlite:///{tmp_path / 'race.db'}", connect_args={"timeout": 30}
        )
    else:
        engine = create_engine(
            os.environ["TEST_POSTGRES_URL"], pool_size=CONTENDERS + 2
        )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    if request.param == "postgres":
        cleanup = create_engine(os.environ["TEST_POSTGRES_URL"])
        Base.metadata.drop_all(cleanup)
        cleanup.dispose()


def _user(session: Session, role: str) -> User:
    user = User(
        email=f"{role}-{uuid.uuid4().hex[:8]}@race.example",
        password_hash="not-a-real-hash",
        full_name=f"Race {role}",
        role=role,
        is_active=True,
        is_synthetic=True,
    )
    session.add(user)
    session.flush()
    return user


def _race(engine: Engine, slot_id: uuid.UUID, user_ids: list[uuid.UUID]) -> list[str]:
    """Everyone books the same slot at the same moment. Returns what happened."""
    barrier = threading.Barrier(len(user_ids))
    outcomes: list[str] = []
    lock = threading.Lock()

    def contend(user_id: uuid.UUID) -> None:
        with Session(engine) as session:
            user = session.get(User, user_id)
            assert user is not None
            barrier.wait()
            try:
                appointments.book(session, user, slot_id)
                result = "won"
            except AppError as error:
                result = f"lost:{error.status_code}:{error.code}"
        with lock:
            outcomes.append(result)

    threads = [threading.Thread(target=contend, args=(uid,)) for uid in user_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return outcomes


def test_exactly_one_of_several_simultaneous_bookings_wins(
    race_engine: Engine,
) -> None:
    with Session(race_engine) as session:
        doctor = _user(session, "doctor")
        profile = DoctorProfile(user_id=doctor.id, specialty="Race", is_synthetic=True)
        session.add(profile)
        session.flush()
        patient_user_ids: list[uuid.UUID] = []
        for _ in range(CONTENDERS):
            patient = _user(session, "patient")
            session.add(PatientProfile(user_id=patient.id, is_synthetic=True))
            patient_user_ids.append(patient.id)
        start = utcnow() + timedelta(days=1)
        slot_ids: list[uuid.UUID] = []
        for index in range(ROUNDS):
            slot = AvailabilitySlot(
                doctor_id=profile.id,
                starts_at=start + timedelta(hours=index),
                ends_at=start + timedelta(hours=index, minutes=30),
                is_synthetic=True,
            )
            session.add(slot)
            session.flush()
            slot_ids.append(slot.id)
        session.commit()

    for slot_id in slot_ids:
        outcomes = _race(race_engine, slot_id, patient_user_ids)
        assert outcomes.count("won") == 1, outcomes
        assert outcomes.count("lost:409:SLOT_UNAVAILABLE") == CONTENDERS - 1, outcomes

    with Session(race_engine) as session:
        per_slot = session.execute(
            select(Appointment.slot_id, func.count()).group_by(Appointment.slot_id)
        ).all()
        assert len(per_slot) == ROUNDS
        assert all(count == 1 for _, count in per_slot)
