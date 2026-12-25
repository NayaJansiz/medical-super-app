from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.modules.auth import login_limiter
from tests.conftest import PASSWORD, MakeUser

LOGIN = "/api/v1/auth/login"


@pytest.fixture(autouse=True)
def clean_limiter() -> Iterator[None]:
    login_limiter.reset()
    yield
    login_limiter.reset()


def attempt(client: TestClient, email: str, password: str) -> int:
    return client.post(LOGIN, json={"email": email, "password": password}).status_code


def test_wrong_password_is_blocked_after_limit(
    client: TestClient, make_user: MakeUser
) -> None:
    user = make_user("patient")
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        assert attempt(client, user.email, "wrong-password-xyz") == 401
    blocked = client.post(
        LOGIN, json={"email": user.email, "password": "wrong-password-xyz"}
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"


def test_correct_password_is_also_blocked_while_limited(
    client: TestClient, make_user: MakeUser
) -> None:
    user = make_user("patient")
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        attempt(client, user.email, "wrong-password-xyz")
    assert attempt(client, user.email, PASSWORD) == 429


def test_unknown_email_is_limited_the_same_way(client: TestClient) -> None:
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        assert attempt(client, "nobody@example.com", "wrong-password-xyz") == 401
    assert attempt(client, "nobody@example.com", "wrong-password-xyz") == 429


def test_email_case_and_spaces_do_not_bypass(client: TestClient) -> None:
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        attempt(client, "Nobody@Example.com", "wrong-password-xyz")
    assert attempt(client, " nobody@example.com ", "wrong-password-xyz") == 429


def test_success_resets_the_counter(client: TestClient, make_user: MakeUser) -> None:
    user = make_user("patient")
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR - 1):
        attempt(client, user.email, "wrong-password-xyz")
    assert attempt(client, user.email, PASSWORD) == 200
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR - 1):
        assert attempt(client, user.email, "wrong-password-xyz") == 401
    assert attempt(client, user.email, PASSWORD) == 200


def test_other_accounts_are_not_affected(
    client: TestClient, make_user: MakeUser
) -> None:
    victim = make_user("patient")
    other = make_user("doctor")
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        attempt(client, victim.email, "wrong-password-xyz")
    assert attempt(client, other.email, PASSWORD) == 200


def test_address_wide_limit(client: TestClient) -> None:
    for i in range(login_limiter.MAX_FAILURES_PER_ADDRESS):
        attempt(client, f"user{i}@example.com", "wrong-password-xyz")
    assert attempt(client, "brand-new@example.com", "wrong-password-xyz") == 429


def test_window_expires(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(login_limiter.time, "monotonic", lambda: now[0])
    for _ in range(login_limiter.MAX_FAILURES_PER_PAIR):
        attempt(client, "nobody@example.com", "wrong-password-xyz")
    assert attempt(client, "nobody@example.com", "wrong-password-xyz") == 429
    now[0] += login_limiter.WINDOW_SECONDS + 1
    assert attempt(client, "nobody@example.com", "wrong-password-xyz") == 401


def test_forged_addresses_do_not_avoid_the_account_limit(
    client: TestClient, make_user: MakeUser
) -> None:
    """uvicorn with --forwarded-allow-ips='*' believes the first address."""
    user = make_user("patient")
    proxied = TestClient(ProxyHeadersMiddleware(client.app, trusted_hosts="*"))
    codes = [
        proxied.post(
            LOGIN,
            json={"email": user.email, "password": "wrong-password-xyz"},
            headers={"X-Forwarded-For": f"198.51.100.{i}, 203.0.113.9"},
        ).status_code
        for i in range(login_limiter.MAX_FAILURES_PER_EMAIL + 1)
    ]
    assert codes[-2:] == [401, 429]
