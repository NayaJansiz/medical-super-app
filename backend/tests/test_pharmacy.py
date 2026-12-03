import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.pharmacy import service
from app.modules.pharmacy.models import Drug, InteractionRule
from app.scripts import seed
from tests.conftest import MakeUser
from tests.helpers import login

DRUGS = "/api/v1/drugs"
CHECK = "/api/v1/interactions/check"


def add_drug(
    engine: Engine,
    brand: str,
    ingredient: str,
    strength: str = "100 mg",
    *,
    verified: bool = False,
    dose: str | None = "Take 1 tablet (test data)",
) -> str:
    with Session(engine) as session:
        drug = Drug(
            brand=brand,
            active_ingredient=ingredient,
            strength=strength,
            form="tablet",
            dose_guidance=dose,
            source="Test source",
            verification_status="verified" if verified else "unverified",
            is_synthetic=True,
        )
        session.add(drug)
        session.commit()
        return str(drug.id)


def add_rule(
    engine: Engine,
    first: str,
    second: str,
    severity: str,
    *,
    verified: bool = False,
) -> None:
    a, b = service.pair_key(first, second)
    with Session(engine) as session:
        session.add(
            InteractionRule(
                ingredient_a=a,
                ingredient_b=b,
                severity=severity,
                description=f"{severity} test rule",
                source="Test source",
                verification_status="verified" if verified else "unverified",
                is_synthetic=True,
            )
        )
        session.commit()


@pytest.fixture
def reader(client: TestClient, make_user: MakeUser) -> TestClient:
    login(client, make_user("pharmacist"))
    return client


# --- search and detail -----------------------------------------------------


def test_search_by_brand_and_ingredient_is_case_insensitive(
    reader: TestClient, engine: Engine
) -> None:
    add_drug(engine, "Alphamed", "alpharin")
    add_drug(engine, "Betazol", "betazol")
    by_brand = reader.get(DRUGS, params={"q": "ALPHA"}).json()
    assert [d["brand"] for d in by_brand] == ["Alphamed"]
    by_ingredient = reader.get(DRUGS, params={"q": "betaz"}).json()
    assert [d["brand"] for d in by_ingredient] == ["Betazol"]
    assert reader.get(DRUGS, params={"q": "nothing-matches"}).json() == []


def test_search_validation_and_paging(reader: TestClient, engine: Engine) -> None:
    for index in range(3):
        add_drug(engine, f"Multi {index}", "multirin", f"{index + 1} mg")
    for params in (
        {},
        {"q": "a"},
        {"q": "x" * 101},
        {"q": "multi", "limit": 0},
        {"q": "multi", "limit": 101},
        {"q": "multi", "offset": -1},
    ):
        response = reader.get(DRUGS, params=params)
        assert response.status_code == 400, params
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    page = reader.get(DRUGS, params={"q": "multi", "limit": 2}).json()
    rest = reader.get(DRUGS, params={"q": "multi", "limit": 2, "offset": 2}).json()
    assert [d["brand"] for d in page] == ["Multi 0", "Multi 1"]
    assert [d["brand"] for d in rest] == ["Multi 2"]


def test_detail_and_unknown_drug(reader: TestClient, engine: Engine) -> None:
    drug_id = add_drug(engine, "Alphamed", "alpharin")
    body = reader.get(f"{DRUGS}/{drug_id}").json()
    assert body["brand"] == "Alphamed"
    assert body["source"] == "Test source"
    assert reader.get(f"{DRUGS}/{uuid.uuid4()}").status_code == 404
    assert reader.get(f"{DRUGS}/not-a-uuid").status_code == 400


# --- safety rules ----------------------------------------------------------


def test_dose_is_hidden_unless_the_drug_is_verified(
    reader: TestClient, engine: Engine
) -> None:
    unverified = add_drug(engine, "Unver", "unverin", dose="SECRET-DOSE-UNVERIFIED")
    verified = add_drug(engine, "Ver", "verin", dose="Take 1 tablet", verified=True)
    hidden = reader.get(f"{DRUGS}/{unverified}")
    assert hidden.json()["dose_guidance"] is None
    assert (
        hidden.json()["dose_guidance_note"]
        == "Not shown: this drug's data is unverified."
    )
    assert "SECRET-DOSE-UNVERIFIED" not in hidden.text
    shown = reader.get(f"{DRUGS}/{verified}").json()
    assert shown["dose_guidance"] == "Take 1 tablet"
    assert shown["dose_guidance_note"] is None
    # The dose is also hidden in search results and alternatives.
    assert "SECRET-DOSE-UNVERIFIED" not in reader.get(DRUGS, params={"q": "unver"}).text


def test_unverified_drug_without_dose_has_no_dose_note(
    reader: TestClient, engine: Engine
) -> None:
    drug_id = add_drug(engine, "NoDose", "nodosin", dose=None)
    body = reader.get(f"{DRUGS}/{drug_id}").json()
    assert body["dose_guidance"] is None
    assert body["dose_guidance_note"] is None


def test_every_answer_carries_a_status_and_notice(
    reader: TestClient, engine: Engine
) -> None:
    first = add_drug(engine, "Alphamed", "alpharin")
    second = add_drug(engine, "Betazol", "betazol")
    add_rule(engine, "alpharin", "betazol", "severe")
    for body in (
        reader.get(f"{DRUGS}/{first}").json(),
        reader.get(DRUGS, params={"q": "alpha"}).json()[0],
        reader.post(CHECK, json={"drug_ids": [first, second]}).json(),
    ):
        assert body["verification_status"] == "unverified"
        assert "not medical advice" in body["notice"].lower()


# --- alternatives ----------------------------------------------------------


def test_alternatives_need_the_same_ingredient_and_strength(
    reader: TestClient, engine: Engine
) -> None:
    base = add_drug(engine, "Alphamed 100", "alpharin", "100 mg")
    same = add_drug(engine, "Alphafast 100", "alpharin", "100 mg")
    add_drug(engine, "Alphamed 200", "alpharin", "200 mg")  # other strength
    add_drug(engine, "Betazol 100", "betazol", "100 mg")  # other ingredient
    found = reader.get(f"{DRUGS}/{base}/alternatives").json()
    assert [d["id"] for d in found] == [same]  # not itself, not the others
    assert reader.get(f"{DRUGS}/{same}/alternatives").json()[0]["id"] == base


def test_alternatives_edge_cases(reader: TestClient, engine: Engine) -> None:
    alone = add_drug(engine, "Lonely", "lonelin")
    assert reader.get(f"{DRUGS}/{alone}/alternatives").json() == []
    assert reader.get(f"{DRUGS}/{uuid.uuid4()}/alternatives").status_code == 404


# --- interaction checker ---------------------------------------------------


@pytest.fixture
def abc(engine: Engine) -> dict[str, str]:
    """Three drugs: A and B interact severely, A and C have no rule."""
    ids = {
        "A": add_drug(engine, "Alphamed", "alpharin"),
        "B": add_drug(engine, "Betazol", "betazol"),
        "C": add_drug(engine, "Gammavir", "gammavir"),
    }
    add_rule(engine, "alpharin", "betazol", "severe")
    return ids


def test_known_pair_is_severe_and_unknown_pair_is_none(
    reader: TestClient, abc: dict[str, str]
) -> None:
    severe = reader.post(CHECK, json={"drug_ids": [abc["A"], abc["B"]]}).json()
    assert severe["overall_severity"] == "severe"
    assert [f["severity"] for f in severe["findings"]] == ["severe"]
    none = reader.post(CHECK, json={"drug_ids": [abc["A"], abc["C"]]}).json()
    assert none["overall_severity"] == "none"
    finding = none["findings"][0]
    assert finding["severity"] == "none"
    assert "not proof" in finding["description"]
    assert finding["verification_status"] == "unverified"


def test_pair_order_does_not_matter(reader: TestClient, abc: dict[str, str]) -> None:
    forward = reader.post(CHECK, json={"drug_ids": [abc["A"], abc["B"]]}).json()
    backward = reader.post(CHECK, json={"drug_ids": [abc["B"], abc["A"]]}).json()
    assert forward["overall_severity"] == backward["overall_severity"] == "severe"
    assert (
        forward["findings"][0]["description"] == backward["findings"][0]["description"]
    )


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        (("minor",), "minor"),
        (("minor", "moderate"), "moderate"),
        (("moderate", "severe", "minor"), "severe"),
        ((), "none"),
    ],
)
def test_overall_is_the_highest_severity(
    reader: TestClient,
    engine: Engine,
    severities: tuple[str, ...],
    expected: str,
) -> None:
    names = ["aa", "bb", "cc", "dd"]
    ids = [add_drug(engine, f"Drug {n}", n) for n in names]
    for index, severity in enumerate(severities):
        add_rule(engine, names[0], names[index + 1], severity)
    body = reader.post(CHECK, json={"drug_ids": ids}).json()
    assert body["overall_severity"] == expected
    ranks = {"severe": 3, "moderate": 2, "minor": 1, "none": 0}
    scores = [ranks[f["severity"]] for f in body["findings"]]
    assert scores == sorted(scores, reverse=True)  # worst first
    assert len(body["findings"]) == 6  # every pair of 4 drugs is reported


def test_two_brands_of_the_same_ingredient_use_the_same_rule(
    reader: TestClient, engine: Engine, abc: dict[str, str]
) -> None:
    other_a = add_drug(engine, "Alphafast", "alpharin")
    body = reader.post(CHECK, json={"drug_ids": [other_a, abc["B"]]}).json()
    assert body["overall_severity"] == "severe"


def test_ingredient_case_and_spaces_are_normalized(
    reader: TestClient, engine: Engine
) -> None:
    first = add_drug(engine, "Mixed One", "alpharin")
    second = add_drug(engine, "Mixed Two", "betazol")
    add_rule(engine, "  BETAZOL ", "Alpharin", "moderate")  # messy input is normalized
    body = reader.post(CHECK, json={"drug_ids": [first, second]}).json()
    assert body["overall_severity"] == "moderate"


def test_result_is_verified_only_when_everything_is_verified(
    reader: TestClient, engine: Engine
) -> None:
    first = add_drug(engine, "V1", "alpharin", verified=True)
    second = add_drug(engine, "V2", "betazol", verified=True)
    add_rule(engine, "alpharin", "betazol", "severe", verified=True)
    body = reader.post(CHECK, json={"drug_ids": [first, second]}).json()
    assert body["verification_status"] == "verified"
    third = add_drug(engine, "V3", "gammavir", verified=True)
    mixed = reader.post(CHECK, json={"drug_ids": [first, second, third]}).json()
    assert mixed["verification_status"] == "unverified"  # the "no rule" pair
    unver = add_drug(engine, "U1", "deltacin")
    assert (
        reader.post(CHECK, json={"drug_ids": [first, unver]}).json()[
            "verification_status"
        ]
        == "unverified"
    )


def test_checker_validation(reader: TestClient, abc: dict[str, str]) -> None:
    many = [str(uuid.uuid4()) for _ in range(11)]
    bad_bodies = [
        {},
        {"drug_ids": []},
        {"drug_ids": [abc["A"]]},  # one drug is not a combination
        {"drug_ids": [abc["A"], abc["A"]]},  # duplicates
        {"drug_ids": many},  # too many
        {"drug_ids": ["not-a-uuid", abc["A"]]},
        {"drug_ids": "nope"},
    ]
    for body in bad_bodies:
        response = reader.post(CHECK, json=body)
        assert response.status_code == 400, body
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    unknown = reader.post(CHECK, json={"drug_ids": [abc["A"], str(uuid.uuid4())]})
    assert unknown.status_code == 404


# --- unit tests and database rules -----------------------------------------


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("b", "a", ("a", "b")),
        ("a", "b", ("a", "b")),
        ("  Zeta ", "alpha", ("alpha", "zeta")),
        ("SAME", "same", ("same", "same")),
    ],
)
def test_pair_key_is_ordered_and_normalized(
    first: str, second: str, expected: tuple[str, str]
) -> None:
    assert service.pair_key(first, second) == expected


def _rule(**overrides: str) -> InteractionRule:
    values = {
        "ingredient_a": "aa",
        "ingredient_b": "bb",
        "severity": "minor",
        "description": "d",
        "source": "s",
        "verification_status": "unverified",
    }
    values.update(overrides)
    return InteractionRule(**values)


@pytest.mark.parametrize(
    "bad",
    [
        {"ingredient_a": "bb", "ingredient_b": "aa"},  # wrong order
        {"ingredient_a": "aa", "ingredient_b": "aa"},  # same ingredient
        {"severity": "none"},  # "none" is never stored
        {"severity": "catastrophic"},
        {"verification_status": "maybe"},
    ],
)
def test_database_rejects_bad_rules(engine: Engine, bad: dict[str, str]) -> None:
    with Session(engine) as session:
        session.add(_rule(**bad))
        with pytest.raises(IntegrityError):
            session.commit()


def test_database_rejects_a_duplicate_pair_and_bad_drugs(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(_rule())
        session.commit()
        session.add(_rule())
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(
            Drug(
                brand="X",
                active_ingredient="x",
                strength="1 mg",
                form="tablet",
                source="s",
                verification_status="trust-me",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


# --- seed data -------------------------------------------------------------


def test_seed_is_complete_synthetic_unverified_and_repeatable(engine: Engine) -> None:
    from sqlalchemy import func, select

    with Session(engine) as session:
        created = seed.seed_pharmacy(session)
        assert created == len(seed.DEMO_DRUGS) + len(seed.DEMO_RULES)
        assert seed.seed_pharmacy(session) == 0  # safe to run twice
        drugs = session.scalars(select(Drug)).all()
        assert 20 <= len(drugs) <= 30
        assert all(
            d.is_synthetic and d.verification_status == "unverified" for d in drugs
        )
        assert all(d.source and "Synthetic" in d.source for d in drugs)
        rules = session.scalar(select(func.count()).select_from(InteractionRule))
        assert rules == len(seed.DEMO_RULES)


def test_seeded_known_pair_and_alternatives_work(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    with Session(engine) as session:
        seed.seed_pharmacy(session)
    login(client, make_user("patient"))

    def drug_id(brand: str) -> str:
        found = client.get(DRUGS, params={"q": brand}).json()
        return str(next(d["id"] for d in found if d["brand"] == brand))

    a, b, c = drug_id("Alphamed 100"), drug_id("Betazol 100"), drug_id("Gammavir 250")
    assert (
        client.post(CHECK, json={"drug_ids": [a, b]}).json()["overall_severity"]
        == "severe"
    )
    assert (
        client.post(CHECK, json={"drug_ids": [a, c]}).json()["overall_severity"]
        == "none"
    )
    alternatives = client.get(f"{DRUGS}/{a}/alternatives").json()
    assert [d["brand"] for d in alternatives] == ["Alphafast 100"]
    assert alternatives[0]["dose_guidance"] is None  # seeded data is unverified
