"""D2a: the check that runs against the live site after a deploy."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts" / "smoke.py"
COMMIT = "a" * 40
PAGE = '<script type="module" src="/assets/app-1.js"></script>'
SECRET = "synthetic-smoke-password"

GOOD: dict[str, tuple[int, str]] = {
    "/health": (200, f'{{"status":"ok","commit":"{COMMIT}"}}'),
    "/ready": (200, "{}"),
    "/login": (200, PAGE),
    "/assets/app-1.js": (200, "console.log(1)"),
    "/api/v1/me": (401, "{}"),
    "/api/v1/auth/login": (200, "{}"),
    "/api/v1/dashboard": (200, "{}"),
    "/api/v1/auth/logout": (200, "{}"),
}


@pytest.fixture
def smoke(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("smoke", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("SMOKE_EMAIL", "smoke@example.test")
    monkeypatch.setenv("SMOKE_PASSWORD", SECRET)
    return module


def run(
    smoke: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    changed: dict[str, tuple[int, str]],
    *extra: str,
) -> tuple[int, list[str]]:
    asked: list[str] = []

    def call(
        self: object, path: str, body: object = None, post: bool = False
    ) -> tuple[int, str]:
        asked.append(path)
        return {**GOOD, **changed}[path]

    monkeypatch.setattr(smoke.Site, "call", call)
    return smoke.main(["https://site.example", *extra]), asked


def test_a_healthy_site_passes_every_check(
    smoke: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, asked = run(smoke, monkeypatch, {}, "--commit", COMMIT)
    assert code == 0
    assert asked == list(GOOD)


@pytest.mark.parametrize(
    ("path", "answer"),
    [
        ("/ready", (503, "{}")),
        ("/ready", (0, "")),
        ("/login", (200, "<html>nothing here</html>")),
        ("/assets/app-1.js", (200, PAGE)),
        ("/api/v1/me", (200, "{}")),
        ("/api/v1/me", (500, "{}")),
        ("/api/v1/auth/login", (401, "{}")),
        ("/api/v1/dashboard", (500, "{}")),
    ],
)
def test_each_broken_part_fails(
    smoke: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    path: str,
    answer: tuple[int, str],
) -> None:
    code, _ = run(smoke, monkeypatch, {path: answer})
    assert code == 1
    printed = capsys.readouterr()
    assert "FAILED" in printed.err
    assert SECRET not in printed.out + printed.err


def test_the_old_version_still_running_is_a_failure(
    smoke: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(smoke.time, "sleep", lambda _: None)
    code, asked = run(smoke, monkeypatch, {}, "--commit", "b" * 40, "--wait", "0")
    assert code == 1
    assert set(asked) == {"/health"}


def test_without_an_account_it_does_not_try_to_sign_in(
    smoke: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SMOKE_PASSWORD")
    code, asked = run(smoke, monkeypatch, {})
    assert code == 0
    assert "/api/v1/auth/login" not in asked


@pytest.mark.parametrize("health", [(0, ""), (200, "<html>"), (200, '{"a":1}')])
def test_an_unknown_live_version_prints_nothing(
    smoke: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    health: tuple[int, str],
) -> None:
    code, _ = run(smoke, monkeypatch, {"/health": health}, "--print-commit")
    assert (code, capsys.readouterr().out.strip()) == (0, "")
