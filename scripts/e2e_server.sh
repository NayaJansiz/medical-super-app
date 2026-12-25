#!/usr/bin/env bash
# Starts the built app on a fresh, seeded database for the browser tests.
# Playwright runs this (frontend/playwright.config.ts).
#
# It erases the database it is given, so it uses its own variable, never
# DATABASE_URL, and refuses anything that is not on this machine.
set -euo pipefail
cd "$(dirname "$0")/.."

url="${E2E_DATABASE_URL:-}"
if [[ ! "$url" =~ ^postgresql(\+psycopg)?://([^@/?]*@)?(localhost|127\.0\.0\.1)(:[0-9]+)?/[A-Za-z0-9_]*e2e[A-Za-z0-9_]*$ ]]; then
  echo "Set E2E_DATABASE_URL to a Postgres database on localhost with 'e2e' in its name." >&2
  exit 1
fi

# Both, so that nothing in .env can point the migrations elsewhere.
export DATABASE_URL="$url" DATABASE_URL_DIRECT="$url"
export APP_ENV=development AI_PROVIDER=mock PYTHONPATH=backend
export SEED_PASSWORD="${E2E_PASSWORD:?}"

uv run alembic -c backend/alembic.ini downgrade base
uv run alembic -c backend/alembic.ini upgrade head
uv run python -m app.scripts.seed
exec uv run uvicorn app.main:app --app-dir backend --port "${E2E_PORT:?}" --log-level warning
