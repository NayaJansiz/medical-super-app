# Everything ready on Replit (Replit Core ends Thu 3 Dec)

Source of truth is GitHub. Replit is a working copy. Menu names may differ slightly in your Replit.

## A. Pull the repo into Replit
1. Open the Repl for `NayaJansiz/medical-super-app`. Shell:
   `git status` (must be clean; if not: `git stash`), then `git pull origin main`.
2. Repeat the pull after every merged PR. Never edit on Replit and on GitHub at the same time.
3. Do not use Replit Agent for feature work (TEAM.md). Shell + editor only.

## B. Secrets (Tools > Secrets)
`DATABASE_URL` (set by Replit Postgres), `SESSION_SECRET` (long random), `APP_ENV=development`,
`SEED_PASSWORD` (any strong demo password), `AI_PROVIDER=mock`, `AI_KILL_SWITCH=false`,
`JITSI_BASE_URL=https://meet.jit.si`. Add `GEMINI_API_KEY` / `GROQ_API_KEY` only after B4 passes.

## C. Install, migrate, seed, run (Shell, repo root)
```
uv sync && pnpm install
make migrate        # runs all migrations up to head
make seed           # needs SEED_PASSWORD
make dev            # API 8000 + Vite 5000; open the webview
```
Check: `make check` is green; `/health` returns ok.

## D. After each new bundle from Claude
Upload files to GitHub as a PR, merge, then on Replit: `git pull origin main && uv sync && pnpm install && make migrate && make seed`.
(`make seed` is safe to repeat only if the seed script skips existing rows; if it errors on duplicates, ignore it.)

## E. Before Replit Core ends (do this today)
1. Everything merged and pulled; `git log -1` on Replit equals GitHub main.
2. Database backup: `pg_dump "$DATABASE_URL" > backup_$(date +%F).sql`, download the file. It holds synthetic data only.
3. Download a zip of the Repl as a second copy.
4. Note which secrets you used (names only) in your own notes.
5. After the plan ends, run the project elsewhere using README "Run from a clean clone" with a free Postgres (Neon or Supabase) as `DATABASE_URL`.
