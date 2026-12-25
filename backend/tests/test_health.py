import pytest
from fastapi.testclient import TestClient

from app import main
from app.core import database


class NoDatabase:
    """Fails the test if anything tries to connect."""

    def __getattr__(self, name: str) -> object:
        raise AssertionError(f"/health touched the database ({name})")


def test_health_never_touches_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "engine", NoDatabase())
    response = TestClient(main.app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
