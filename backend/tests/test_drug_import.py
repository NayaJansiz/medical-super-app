"""CSV drug import: authorization, dry run, validation, limits, audit."""

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.modules.auth.roles import ALL_ROLES
from app.modules.pharmacy.models import Drug
from tests.conftest import MakeUser
from tests.helpers import audit_rows, login

URL = "/api/v1/admin/drugs/import"
HEADER = "brand,active_ingredient,strength,form,source,dose_guidance\n"
GOOD = HEADER + "Zeta, ZetaRin ,5 mg,tablet,invented,take one\n"


def upload(client: TestClient, content: str | bytes, query: str = "") -> Response:
    data = content.encode() if isinstance(content, str) else content
    return client.post(URL + query, files={"file": ("drugs.csv", data, "text/csv")})


def drugs(engine: Engine) -> list[Drug]:
    with Session(engine) as session:
        return list(session.scalars(select(Drug)).all())


@pytest.mark.parametrize("role", ALL_ROLES)
def test_role_matrix(
    client: TestClient, make_user: MakeUser, engine: Engine, role: str
) -> None:
    login(client, make_user(role))
    response = upload(client, GOOD, "?dry_run=false")
    allowed = role in {"pharmacist", "super_admin"}
    assert response.status_code == (200 if allowed else 403), response.text
    assert len(drugs(engine)) == (1 if allowed else 0)


def test_requires_login(client: TestClient, engine: Engine) -> None:
    assert upload(client, GOOD, "?dry_run=false").status_code == 401
    assert drugs(engine) == []


def test_dry_run_is_the_default_and_saves_nothing(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    login(client, make_user("pharmacist"))
    assert upload(client, GOOD).json() == {"created": 1, "skipped": 0, "errors": []}
    assert drugs(engine) == []
    assert [r.action for r in audit_rows(engine)] == ["drug.import.dry_run"]


def test_import_is_unverified_deduplicated_and_audited_with_counts_only(
    client: TestClient, make_user: MakeUser, engine: Engine
) -> None:
    login(client, make_user("pharmacist"))
    content = (
        "﻿"
        + GOOD
        + "ZETA,zetarin,5 MG,tablet,invented,\n"  # same brand and strength
        + "\n"
        + ",x,1 mg,tablet,invented,\n"
        + "Eta,etarin,1 mg\n"
    )
    body = upload(client, content, "?dry_run=false").json()
    assert (body["created"], body["skipped"]) == (1, 1)
    assert [e["row"] for e in body["errors"]] == [5, 6]
    (drug,) = drugs(engine)
    assert drug.active_ingredient == "zetarin"
    assert drug.verification_status == "unverified"
    assert drug.is_synthetic
    shown = client.get(f"/api/v1/drugs/{drug.id}").json()
    assert shown["dose_guidance"] is None
    again = upload(client, GOOD, "?dry_run=false").json()
    assert (again["created"], again["skipped"]) == (0, 1)
    assert audit_rows(engine)[0].detail == "created=1 skipped=1 errors=2"


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", "INVALID_CSV"),
        (b"\xff\xfe\x00", "INVALID_CSV"),
        (HEADER.encode() + b'"unclosed', "INVALID_CSV"),
        (b"brand,strength\n", "INVALID_HEADER"),
        (HEADER.strip().encode() + b",verification_status\n", "INVALID_HEADER"),
        (HEADER.strip().encode() + b",brand\n", "INVALID_HEADER"),
        (HEADER.encode() + b"a,b,c,d,e,f\n" * 1001, "TOO_MANY_ROWS"),
        (b"x" * (2 * 1024 * 1024 + 1), "FILE_TOO_LARGE"),
    ],
)
def test_bad_files_are_rejected_whole(
    client: TestClient,
    make_user: MakeUser,
    engine: Engine,
    content: bytes,
    code: str,
) -> None:
    login(client, make_user("pharmacist"))
    response = upload(client, content, "?dry_run=false")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert drugs(engine) == []


def test_exactly_1000_rows_is_allowed(client: TestClient, make_user: MakeUser) -> None:
    login(client, make_user("pharmacist"))
    rows = "".join(f"B{i},x,1 mg,tablet,invented,\n" for i in range(1000))
    assert upload(client, HEADER + rows).json()["created"] == 1000


def test_too_long_and_nul_cells_are_row_errors(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("pharmacist"))
    content = (
        HEADER
        + f"{'a' * 121},x,1 mg,tablet,invented,\n"
        + "Nu\x00l,x,1 mg,tablet,invented,\n"
    )
    response = upload(client, content)
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 0
    assert [e["row"] for e in response.json()["errors"]] == [2, 3]


def test_missing_file_is_a_validation_error(
    client: TestClient, make_user: MakeUser
) -> None:
    login(client, make_user("pharmacist"))
    assert client.post(URL).status_code == 400
