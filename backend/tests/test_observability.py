"""O1a: request numbers, and logs without personal details."""

import json
import logging
import os
import socket
import subprocess
import sys
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.errors import install_error_handlers
from app.core.observability import (
    REQUEST_ID_HEADER,
    JsonFormatter,
    install_observability,
)

EMAIL = "someone.private@example.test"


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("APP_ENV", "test")
    app = FastAPI()
    install_error_handlers(app)
    install_observability(app)

    @app.get("/people/{email}")
    def person(email: str) -> dict[str, str]:
        logging.getLogger("app.test").info("looking")
        return {"ok": "yes"}

    @app.get("/broken/{email}")
    def broken(email: str) -> None:
        with create_engine("sqlite://").connect() as connection:
            connection.execute(text("INSERT INTO missing VALUES (:e)"), {"e": email})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return TestClient(app, raise_server_exceptions=False)


def lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, object]]:
    return [json.loads(line) for line in caplog.text.splitlines()]


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    # The test client's own log, which the server never has.
    caplog.set_level(logging.WARNING, logger="httpx")
    caplog.set_level(logging.INFO)
    caplog.handler.setFormatter(JsonFormatter())
    return caplog


def test_one_line_per_request_with_the_route_not_the_address(
    web: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    response = web.get(f"/people/{EMAIL}?phone=0999", headers={"Cookie": "session=x"})
    number = response.headers[REQUEST_ID_HEADER]
    found = [line for line in lines(logs) if line["logger"] == "app.request"]
    assert len(found) == 1
    assert found[0]["route"] == "/people/{email}"
    assert (found[0]["method"], found[0]["status"]) == ("GET", 200)
    assert found[0]["request_id"] == number
    for private in (EMAIL, "0999", "session=x"):
        assert private not in logs.text


def test_other_lines_of_the_request_carry_its_number(
    web: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    number = web.get("/people/a").headers[REQUEST_ID_HEADER]
    looking = [line for line in lines(logs) if line["message"] == "looking"]
    assert [line["request_id"] for line in looking] == [number]


def test_each_request_gets_a_new_number_and_ignores_the_callers(
    web: TestClient,
) -> None:
    sent = {REQUEST_ID_HEADER: "mine\\n"}
    first = web.get("/people/a", headers=sent).headers[REQUEST_ID_HEADER]
    second = web.get("/people/a", headers=sent).headers[REQUEST_ID_HEADER]
    assert first != second
    assert "mine" not in first + second


def test_a_crash_logs_what_and_where_but_no_values(
    web: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    response = web.get(f"/broken/{EMAIL}")
    assert response.status_code == 500
    assert EMAIL not in response.text
    number = response.headers[REQUEST_ID_HEADER]
    crash = [line for line in lines(logs) if line["logger"] == "app.errors"]
    assert len(crash) == 1
    assert crash[0]["request_id"] == number
    assert crash[0]["error"] == ["OperationalError", "OperationalError"]
    assert any("test_observability.py" in str(f) for f in crash[0]["where"])  # type: ignore[attr-defined]
    request = [line for line in lines(logs) if line["logger"] == "app.request"]
    assert (request[0]["level"], request[0]["status"]) == ("error", 500)
    assert EMAIL not in logs.text


def test_unknown_addresses_are_not_repeated(
    web: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    assert web.get(f"/nothing/{EMAIL}").status_code == 404
    assert [line["route"] for line in lines(logs)] == ["(no such route)"]


def test_health_checks_are_not_logged(
    web: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    assert REQUEST_ID_HEADER in web.get("/health").headers
    assert logs.text == ""


def test_the_real_app_logs_routes(
    client: TestClient, logs: pytest.LogCaptureFixture
) -> None:
    body = {"email": EMAIL, "password": "not-the-password"}
    assert client.post("/api/v1/auth/login", json=body).status_code == 401
    assert client.get("/api/v1/doctors/not-an-id/slots").status_code in (400, 401)
    routes = [x["route"] for x in lines(logs) if x["logger"] == "app.request"]
    assert routes == ["/api/v1/auth/login", "/api/v1/doctors/{doctor_id}/slots"]
    assert EMAIL not in logs.text and "not-the-password" not in logs.text


def test_a_hosted_server_prints_nothing_private(tmp_path: Path) -> None:
    """The real server, because it has loggers of its own that print messages."""
    (tmp_path / "crashing.py").write_text(
        textwrap.dedent("""
        from fastapi import FastAPI
        from app.core.errors import install_error_handlers
        from app.core.observability import install_observability

        app = FastAPI()
        install_error_handlers(app)
        install_observability(app)

        @app.get("/crash/{value}")
        async def crash(value: str) -> None:
            raise ValueError(value)
        """)
    )
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    backend = Path(__file__).parents[1]
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "crashing:app", "--port", str(port)],
        env={
            **os.environ,
            "APP_ENV": "production",
            "PYTHONPATH": f"{backend}{os.pathsep}{tmp_path}",
        },
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    status = None
    try:
        for _ in range(100):
            try:
                url = f"http://127.0.0.1:{port}/crash/{EMAIL}?q=private-query"
                urllib.request.urlopen(url, timeout=5)
            except urllib.error.HTTPError as error:
                status = error.code
                break
            except urllib.error.URLError:
                time.sleep(0.1)
    finally:
        server.terminate()
        output, _ = server.communicate(timeout=10)
    assert status == 500
    assert "ValueError" in output
    assert EMAIL not in output and "private-query" not in output
