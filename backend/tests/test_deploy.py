"""D1: startup checks, serving the built frontend, and /ready."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core import database, readiness
from app.core.startup import main as startup_main
from app.core.startup import startup_problems
from app.core.static import IMMUTABLE, NO_CACHE, install_static

GOOD_SECRET = "x" * 40
GOOD = {
    "APP_ENV": "production",
    "DATABASE_URL": "postgresql://user:pass@host/db",
    "SESSION_SECRET": GOOD_SECRET,
}


# ---- startup checks ---------------------------------------------------------


def test_good_production_settings_pass() -> None:
    assert startup_problems(GOOD) == []


def test_unset_app_env_is_refused() -> None:
    env = {k: v for k, v in GOOD.items() if k != "APP_ENV"}
    assert any("APP_ENV" in p for p in startup_problems(env))


def test_blank_app_env_is_refused() -> None:
    assert any("APP_ENV" in p for p in startup_problems({**GOOD, "APP_ENV": "  "}))


def test_unknown_app_env_is_refused() -> None:
    assert any("APP_ENV" in p for p in startup_problems({**GOOD, "APP_ENV": "prod"}))


@pytest.mark.parametrize("name", ["DATABASE_URL", "SESSION_SECRET"])
def test_missing_required_setting_is_refused(name: str) -> None:
    env = {k: v for k, v in GOOD.items() if k != name}
    assert any(name in p for p in startup_problems(env))


def test_short_secret_is_refused_when_hosted() -> None:
    problems = startup_problems({**GOOD, "SESSION_SECRET": "short"})
    assert any("SESSION_SECRET" in p for p in problems)


def test_placeholder_secret_is_refused_when_hosted() -> None:
    env = {**GOOD, "SESSION_SECRET": "please-CHANGE-ME-" + "x" * 30}
    problems = startup_problems(env)
    assert any("placeholder" in p for p in problems)


def test_short_secret_is_allowed_in_development() -> None:
    env = {**GOOD, "APP_ENV": "development", "SESSION_SECRET": "short"}
    assert startup_problems(env) == []


def test_main_prints_names_and_never_values(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("APP_ENV", "DATABASE_URL", "SESSION_SECRET"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SESSION_SECRET", "super-secret-value")
    assert startup_main() == 1
    error = capsys.readouterr().err
    assert "APP_ENV" in error and "DATABASE_URL" in error
    assert "super-secret-value" not in error


def test_main_returns_zero_for_good_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in GOOD.items():
        monkeypatch.setenv(name, value)
    assert startup_main() == 0


# ---- static serving ---------------------------------------------------------


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets" / "app-abc123.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    return tmp_path


@pytest.fixture
def web(dist: Path) -> TestClient:
    app = FastAPI()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    assert install_static(app, dist) is True
    return TestClient(app)


def test_root_serves_index_without_cache(web: TestClient) -> None:
    response = web.get("/")
    assert response.status_code == 200
    assert "app" in response.text
    assert response.headers["cache-control"] == NO_CACHE


def test_unknown_page_falls_back_to_index(web: TestClient) -> None:
    response = web.get("/dashboard/appointments")
    assert response.status_code == 200
    assert response.text == "<html>app</html>"
    assert response.headers["cache-control"] == NO_CACHE


def test_assets_are_cached_for_a_year(web: TestClient) -> None:
    response = web.get("/assets/app-abc123.js")
    assert response.status_code == 200
    assert response.headers["cache-control"] == IMMUTABLE


def test_other_files_are_served_uncached(web: TestClient) -> None:
    response = web.get("/favicon.svg")
    assert response.status_code == 200
    assert response.headers["cache-control"] == NO_CACHE


def test_missing_asset_is_index_not_a_crash(web: TestClient) -> None:
    assert web.get("/assets/missing.js").status_code == 200


def test_api_paths_never_fall_back_to_index(web: TestClient) -> None:
    for path in ("/api/v1/nothing", "/api"):
        assert web.get(path).status_code == 404


def test_real_routes_win_over_the_page_route(web: TestClient) -> None:
    assert web.get("/health").json() == {"status": "ok"}


def test_path_traversal_cannot_leave_the_build(
    web: TestClient, tmp_path: Path, dist: Path
) -> None:
    secret = dist.parent / "secret.txt"
    secret.write_text("do-not-serve")
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        response = web.get(path)
        assert "do-not-serve" not in response.text


def test_no_build_means_no_page_route(tmp_path: Path) -> None:
    app = FastAPI()
    assert install_static(app, tmp_path / "missing") is False
    assert TestClient(app).get("/").status_code == 404


# ---- /ready -----------------------------------------------------------------


def test_ready_ok(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.main.readiness_problem", lambda: None)
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_503_when_not_ready(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.main.readiness_problem", lambda: "migrations are not at head"
    )
    response = client.get("/ready")
    assert response.status_code == 503
    assert "migrations" in response.text


def test_readiness_needs_a_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "engine", None)
    assert readiness.readiness_problem() == "database unavailable"


def test_readiness_detects_old_migrations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num TEXT)"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('0001')"))
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(readiness, "code_head", lambda: "0010")
    assert readiness.readiness_problem() == "migrations are not at head"


def test_readiness_passes_at_head(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num TEXT)"))
        connection.execute(text("INSERT INTO alembic_version VALUES ('0010')"))
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(readiness, "code_head", lambda: "0010")
    assert readiness.readiness_problem() is None


def test_code_head_reads_the_real_migrations() -> None:
    head = readiness.code_head()
    assert head is not None and head[:4].isdigit()
