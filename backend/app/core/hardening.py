"""Security headers and CORS, installed with install_hardening(app).

Security headers go on every response. API responses (/api/...) also get
Cache-Control: no-store and a CSP that allows nothing, because the API only
returns JSON. Pages get a CSP that allows only our own files. The interactive
docs (/docs, /redoc) load scripts from a CDN, so they get no CSP.
HSTS is sent everywhere except local development (APP_ENV=development).

CORS is OFF by default: the frontend talks to the API through the same origin
(the Vite proxy). To allow another origin, set CORS_ALLOWED_ORIGINS to a comma
separated list of exact origins. "*" is ignored on purpose, because the API
uses cookies.
"""

import os
from typing import Any

from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.body_limit import BodyLimitMiddleware
from app.core.config import cookie_secure

BASE_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
API_HEADERS: dict[str, str] = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
PAGE_CSP = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
DOCS_PATHS = ("/docs", "/redoc")
HSTS = "max-age=31536000; includeSubDomains"


def cors_allowed_origins() -> list[str]:
    raw = os.getenv("CORS_ALLOWED_ORIGINS", "")
    origins = [item.strip().rstrip("/") for item in raw.split(",")]
    return [origin for origin in origins if origin and origin != "*"]


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, hsts: bool = False) -> None:
        self.app = app
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path", ""))
        is_api = path.startswith("/api/")
        is_docs = path.startswith(DOCS_PATHS)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in BASE_HEADERS.items():
                    headers[name] = value
                if is_api:
                    for name, value in API_HEADERS.items():
                        headers[name] = value
                elif not is_docs:
                    headers["Content-Security-Policy"] = PAGE_CSP
                if self.hsts:
                    headers["Strict-Transport-Security"] = HSTS
            await send(message)

        await self.app(scope, receive, send_with_headers)


def install_hardening(app: FastAPI) -> None:
    app.add_middleware(BodyLimitMiddleware)
    origins = cors_allowed_origins()
    if origins:
        cors_options: dict[str, Any] = {
            "allow_origins": origins,
            "allow_credentials": True,
            "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE"],
            "allow_headers": ["Content-Type"],
            "max_age": 600,
        }
        app.add_middleware(CORSMiddleware, **cors_options)
    # Added last, so it is the outermost layer and also covers CORS responses.
    app.add_middleware(SecurityHeadersMiddleware, hsts=cookie_secure())
