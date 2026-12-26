"""Check a deployed site from the outside. Standard library only.

  python3 scripts/smoke.py https://site.example [--commit SHA] [--wait SECONDS]

With --commit it first waits until the site runs that commit. If SMOKE_EMAIL
and SMOKE_PASSWORD are set (a synthetic account), it also signs in, makes one
call and signs out. Nothing it prints contains those values.
"""

import argparse
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any

# A free server that is asleep needs about a minute to answer.
TIMEOUT_SECONDS = 90


class SmokeError(Exception):
    pass


class Site:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar)
        )

    def call(self, path: str, body: Any = None, post: bool = False) -> tuple[int, str]:
        """Status and text. Status 0 means the site did not answer."""
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base + path,
            data=data if data is not None or not post else b"",
            headers={"Content-Type": "application/json", "Origin": self.base},
        )
        try:
            with self._opener.open(request, timeout=TIMEOUT_SECONDS) as answer:
                return answer.status, answer.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode("utf-8", "replace")
        except OSError:
            return 0, ""


def live_commit(site: Site) -> str | None:
    """The commit the site runs, or None when it does not say."""
    status, text = site.call("/health")
    if status != 200:
        return None
    try:
        commit = json.loads(text).get("commit")
    except (ValueError, AttributeError):
        return None
    return commit if isinstance(commit, str) else None


def wait_for(site: Site, commit: str, seconds: float, pause: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while live_commit(site) != commit:
        if time.monotonic() > deadline:
            raise SmokeError(
                f"the site does not run {commit[:7]} after {seconds:.0f} seconds: "
                "read the build log in Render"
            )
        time.sleep(pause)


def expect(name: str, status: int, wanted: int) -> None:
    if status != wanted:
        raise SmokeError(f"{name}: expected {wanted}, got {status or 'no answer'}")
    print(f"ok  {name}")


def check(site: Site, email: str, password: str) -> None:
    status, _ = site.call("/ready")
    expect("the database answers and is up to date", status, 200)

    status, page = site.call("/login")
    expect("a page opens", status, 200)
    script = re.search(r'src="(/assets/[^"]+\.js)"', page)
    if script is None:
        raise SmokeError("a page opens: it does not load the app")
    status, code = site.call(script.group(1))
    # A missing file answers 200 with the page itself.
    if status != 200 or code.lstrip().startswith("<"):
        raise SmokeError("the app's code is missing")
    print("ok  the app's code loads")

    status, _ = site.call("/api/v1/me")
    expect("the API refuses someone who is not signed in", status, 401)

    if not email or not password:
        print("--  sign-in not checked: SMOKE_EMAIL and SMOKE_PASSWORD are not set")
        return
    body = {"email": email, "password": password}
    status, _ = site.call("/api/v1/auth/login", body)
    expect("sign in", status, 200)
    status, _ = site.call("/api/v1/dashboard")
    expect("one call while signed in", status, 200)
    status, _ = site.call("/api/v1/auth/logout", post=True)
    expect("sign out", status, 200)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a deployed site.")
    parser.add_argument("url")
    parser.add_argument("--commit", help="wait until the site runs this commit")
    parser.add_argument("--wait", type=float, default=1200, metavar="SECONDS")
    parser.add_argument(
        "--print-commit", action="store_true", help="only print the live commit"
    )
    options = parser.parse_args(argv)
    site = Site(options.url)
    if options.print_commit:
        print(live_commit(site) or "")
        return 0
    try:
        if options.commit:
            wait_for(site, options.commit, options.wait)
            print(f"ok  the site runs {options.commit[:7]}")
        check(
            site,
            os.environ.get("SMOKE_EMAIL", ""),
            os.environ.get("SMOKE_PASSWORD", ""),
        )
    except SmokeError as error:
        print(f"FAILED  {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
