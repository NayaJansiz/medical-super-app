import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.hardening import (
    BASE_HEADERS,
    HSTS,
    PAGE_CSP,
    cors_allowed_origins,
    install_hardening,
)

ORIGIN = "https://app.example.com"


def make_app() -> FastAPI:
    app = FastAPI()
    install_hardening(app)

    @app.get("/api/v1/ping")
    def ping() -> dict[str, str]:
        return {"ok": "yes"}

    @app.get("/plain")
    def plain() -> dict[str, str]:
        return {"ok": "yes"}

    return app


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)


def test_base_headers_on_every_response() -> None:
    client = TestClient(make_app())
    for path in ("/api/v1/ping", "/plain", "/missing"):
        response = client.get(path)
        for name, value in BASE_HEADERS.items():
            assert response.headers[name] == value, (path, name)


def test_api_responses_are_not_cached_and_have_strict_csp() -> None:
    client = TestClient(make_app())
    api = client.get("/api/v1/ping")
    assert api.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in api.headers["content-security-policy"]
    plain = client.get("/plain")
    assert plain.headers["content-security-policy"] == PAGE_CSP


def test_real_app_has_headers_on_errors_and_docs(client: TestClient) -> None:
    unauth = client.get("/api/v1/me")
    assert unauth.status_code == 401
    assert unauth.headers["x-frame-options"] == "DENY"
    assert unauth.headers["cache-control"] == "no-store"
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert docs.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" not in docs.headers
    assert "content-security-policy" not in docs.headers


def test_hsts_only_outside_development(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        "strict-transport-security" not in TestClient(make_app()).get("/plain").headers
    )
    monkeypatch.setenv("APP_ENV", "production")
    response = TestClient(make_app()).get("/plain")
    assert response.headers["strict-transport-security"] == HSTS


def test_cors_is_off_by_default() -> None:
    client = TestClient(make_app())
    response = client.get("/plain", headers={"Origin": ORIGIN})
    assert "access-control-allow-origin" not in response.headers
    preflight = client.options(
        "/plain",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_cors_allows_only_listed_origins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", f"{ORIGIN}/, https://other.example.com")
    client = TestClient(make_app())
    ok = client.get("/plain", headers={"Origin": ORIGIN})
    assert ok.headers["access-control-allow-origin"] == ORIGIN
    assert ok.headers["access-control-allow-credentials"] == "true"
    bad = client.get("/plain", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in bad.headers


def test_cors_preflight_also_gets_security_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", ORIGIN)
    response = TestClient(make_app()).options(
        "/plain",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers["x-frame-options"] == "DENY"


def test_wildcard_origin_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*, ,")
    assert cors_allowed_origins() == []
    response = TestClient(make_app()).get("/plain", headers={"Origin": ORIGIN})
    assert "access-control-allow-origin" not in response.headers
