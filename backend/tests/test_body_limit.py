from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.body_limit import MAX_BODY_BYTES

LOGIN = "/api/v1/auth/login"


def chunks() -> Iterator[bytes]:
    for _ in range(MAX_BODY_BYTES // 65536 + 2):
        yield b"x" * 65536


@pytest.mark.parametrize("streamed", [False, True])
def test_large_body_is_refused(client: TestClient, streamed: bool) -> None:
    content = chunks() if streamed else b"x" * (MAX_BODY_BYTES + 1)
    response = client.post(
        LOGIN, content=content, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_body_under_the_limit_reaches_the_app(client: TestClient) -> None:
    response = client.post(LOGIN, content=b"x" * (MAX_BODY_BYTES - 1))
    assert response.status_code == 400
