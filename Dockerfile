# syntax=docker/dockerfile:1
# One image serves the API and the built frontend.

# ---- 1. build the frontend -------------------------------------------------
FROM node:20-slim AS web
WORKDIR /repo
RUN npm install -g pnpm@9
COPY pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/package.json
RUN pnpm install --frozen-lockfile
COPY frontend frontend
RUN pnpm --dir frontend build

# ---- 2. run the API --------------------------------------------------------
FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend ./backend
COPY --from=web /repo/frontend/dist ./frontend/dist
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/backend \
    FRONTEND_DIST=/app/frontend/dist
RUN useradd --system --uid 10001 app && chown -R app /app
USER app
EXPOSE 10000
# 1. refuse to boot on unsafe settings  2. migrate (direct URL if given)
# 3. add the invented medicines, only if DEMO_MEDICINES is on
# 4. serve behind the host's proxy so HTTPS and client addresses are correct.
CMD ["sh", "-c", "python -m app.core.startup && DATABASE_URL=\"${DATABASE_URL_DIRECT:-$DATABASE_URL}\" alembic -c backend/alembic.ini upgrade head && python -m app.scripts.demo_medicines && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
