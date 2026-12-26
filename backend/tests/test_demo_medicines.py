"""The DEMO_MEDICINES switch: off by default, repeatable, never beside real data."""

import pytest
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from app.core import database
from app.modules.pharmacy.models import Drug
from app.scripts import demo_medicines
from app.scripts.seed import DEMO_DRUGS


def count(engine: Engine) -> int:
    with Session(engine) as db:
        return db.scalar(select(func.count()).select_from(Drug)) or 0


@pytest.fixture(autouse=True)
def use_test_database(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "engine", engine)


@pytest.mark.parametrize("value", [None, "", "off", "false"])
def test_nothing_is_loaded_unless_switched_on(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    monkeypatch.delenv("DEMO_MEDICINES", raising=False)
    if value is not None:
        monkeypatch.setenv("DEMO_MEDICINES", value)
    demo_medicines.main()
    assert count(engine) == 0


def test_every_start_leaves_one_synthetic_unverified_copy(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MEDICINES", " On ")
    demo_medicines.main()
    demo_medicines.main()
    assert count(engine) == len(DEMO_DRUGS)
    with Session(engine) as db:
        drugs = list(db.scalars(select(Drug)))
    assert all(d.is_synthetic for d in drugs)
    assert {d.verification_status for d in drugs} == {"unverified"}


def test_invented_medicines_are_never_added_beside_real_ones(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MEDICINES", "on")
    demo_medicines.main()
    with Session(engine) as db:
        drugs = list(db.scalars(select(Drug)))
        drugs[0].is_synthetic = False
        for drug in drugs[1:]:
            db.delete(drug)
        db.commit()
    demo_medicines.main()
    assert count(engine) == 1


def test_a_database_problem_is_reported_but_does_not_stop_the_site(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DEMO_MEDICINES", "on")
    monkeypatch.setattr(database, "engine", create_engine("sqlite://"))
    demo_medicines.main()
    assert capsys.readouterr().err == "Demo medicines: failed (OperationalError).\n"
