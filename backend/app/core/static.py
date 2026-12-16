"""Serve the built frontend (frontend/dist) from the API process.

One container serves both the API and the single-page app, so the browser uses
one origin and the session cookie needs no CORS. Installed last, so every real
route (the API, /health, /ready, /docs) is matched first.

- /assets/* are fingerprinted by the build, so they are cached for a year.
- index.html and every other file are never cached, so a deploy shows at once.
- Unknown paths return index.html (the router decides what to show), except
  under /api, which stays a JSON 404.
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

IMMUTABLE = "public, max-age=31536000, immutable"
NO_CACHE = "no-cache"


def default_dist_dir() -> Path:
    configured = os.getenv("FRONTEND_DIST", "").strip()
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[3] / "frontend" / "dist"


def install_static(app: FastAPI, dist: Path | None = None) -> bool:
    """Add the single-page-app route. Returns False when there is no build."""
    root = (dist or default_dist_dir()).resolve()
    index = root / "index.html"
    if not index.is_file():
        return False

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        try:
            candidate = (root / full_path).resolve()
            is_file = bool(full_path) and candidate.is_file()
            inside = candidate.is_relative_to(root)
        except (OSError, ValueError):
            is_file, inside = False, False
        if is_file and inside:
            cache = IMMUTABLE if full_path.startswith("assets/") else NO_CACHE
            return FileResponse(candidate, headers={"Cache-Control": cache})
        return FileResponse(index, headers={"Cache-Control": NO_CACHE})

    return True
