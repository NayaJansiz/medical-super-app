# STATE (the baton). Update at the end of every batch.

Last updated: Wed 16 Dec 2026 · `main` @ `5f19d4f` (S0 merged) + D1 branch · 894 backend tests pass, 1 skipped on the D1 branch · ruff and mypy clean · migration head: 0010 · frontend: 5 pages.
Schedule: `handoff/MASTER_PLAN.md` (replaces the schedule in PLAN.md). Nothing is cut.
Rule: nothing on this board is done until it is merged to `main` and green in CI.

## Batch board (MASTER_PLAN.md section 7)
| ID | Lane | Batch | Status |
|----|------|-------|--------|
| B1..B4 | A | Lab, education and quiz, dashboard and CSV import, real AI provider behind the gateway (mock stays default) | DONE, merged |
| A0 | Naya by hand | Apply `scripts/apply_upgrade.py`, PR, merge; branch ruleset (checks `backend`, `frontend`); Dependabot; Neon project and Render account; keys in a password manager | DONE (upgrade applied in the D1 PR; stray patch files removed in #40). History: PARTLY: ruleset, Neon and Render done; `apply_upgrade.py` NOT yet applied on main (no `migrations` job, no CODEOWNERS or dependabot.yml, `_dot/` still present); a stray `0001-*.patch` sits in the repo root and must be deleted |
| S0 | C | Sync docs to reality (this file, PLAN.md, DECISIONS.md, registries) | DONE in this PR |
| D1 | C | Deploy to Render + Neon | DONE: live at https://medical-super-app.onrender.com (free web service, Docker, manual deploy); login works. Owner still to confirm: `/ready` returns ready, `session` cookie is Secure + HttpOnly, SESSION_SECRET was rotated |
| D2, O1 | C, A+C | CI/CD, observability | todo |
| R1..R3 | A | Live providers and PII safety, pgvector retrieval, AI evaluation | todo, R1 needs D1 |
| F0..F7 | B | Frontend screens | todo, F0 can start now |
| E1..E3, B5a..B7b | A | Email, auth hardening, organizations, care extras, files and OCR, payments | todo |
| DATA1..DATA3 | C | Drug data, lab ranges, knowledge corpus (block Gate G3) | todo |
| Q1..Q5, P1..P3, B8 | mixed | Quality, polish, release v0.1.0 | todo |

## Next batch
R1 (live provider chain; needs GEMINI_API_KEY, optional NVIDIA and OpenRouter keys in Render), then F0 in parallel. In parallel, F0 (lane B) needs no backend change.
Card: MASTER_PLAN.md section 7. Old cards in `handoff/NAYA.md` and `NADEEM.md` are superseded where they conflict.

## Contracts frozen for the frontend
Lab, education, dashboard and CSV import are built (B1 to B3); fields as in NAYA.md.
- Education served questions carry `source` and `is_synthetic`; responses carry `notice` (additions only).
- Dashboard is a flat object; `average_score` is a percentage 0-100 or null; `clinic_admin` gets `{}` until B5b.
- Import: multipart field `file`; `dry_run` is a QUERY parameter (`?dry_run=false` to save). CSV columns: brand, active_ingredient, strength, form, source (required); manufacturer, indications, contraindications, dose_guidance (optional). Row numbers count the header as row 1.

## Session log (newest first)
2026-12-16 claude D1 ticked: live on Render, login verified by owner
2026-12-16 claude D1 code written (not yet deployed) · 894 passed, 1 skipped · ruff and mypy clean · Docker image build NOT tested (no Docker here); frontend build tested with pnpm 9 / Node 20
2026-12-15 claude S0 docs synced · 868 passed, 1 skipped · MASTER_PLAN.md added to handoff/, STATE.md rewritten, PLAN.md and DECISIONS.md updated

## Migration reservations
(none yet; next free number: 0011)

## Env var registry (names only; where each is set)
Existing in `.env.example`; add rows as batches add variables.
SESSION_SECRET      render:prod,staging  local:.env
DATABASE_URL        render:prod,staging  github:secrets (migrations job uses a service container)  local:.env
APP_ENV             render:prod,staging  local:.env
AI_PROVIDER         render:prod,staging  local:.env
GEMINI_API_KEY      render:prod,staging  github:secrets  local:.env  (not set yet)
GROQ_API_KEY        render:prod,staging  github:secrets  local:.env
GROQ_MODEL          render:prod,staging  local:.env  (openai/gpt-oss-120b, works)
DATABASE_URL_DIRECT render:prod,staging  local:.env  (Neon direct string, migrations only)
PORT                render (set by host)
FRONTEND_DIST       Dockerfile
AI_KILL_SWITCH      render:prod,staging  local:.env
OPENROUTER_API_KEY  render:prod,staging  github:secrets  local:.env  (fallback, not set yet)
EMBEDDING_PROVIDER  render:prod,staging  local:.env  (provider chosen in R2)
HF_API_KEY          render:prod,staging  github:secrets  local:.env  (if chosen in R2)
JITSI_BASE_URL      render:prod,staging  local:.env
UPLOAD_MAX_MB       render:prod,staging  local:.env

## Open decisions (owner: Naya)
D1 Render plan for demo day (default: free + ping monitor, paid for demo week) · due before D1 batch
D2 AI providers after the feasibility test (default: Gemini primary, Groq secondary) · due before R1
D3 Email provider that works from your region (default: Resend or Brevo) · due before E1
D4 Data region and legal basis for real patient data (default: synthetic only) · due before G3
D5 Payments: gateway or staff-confirmed manual (default: manual) · due before E3
D6 SMS in scope (default: no)
D7 Named clinical reviewer for drug, lab and corpus data (required for G3)
D8 Production domain name (default: Render's domain)

## Resume at
(nothing split)

## Blockers / notes
- AI provider access from Syria is untested. Mock stays default until `uv run python scripts/feasibility.py` passes against the live APIs (Naya runs it, VPN off). Real providers have only been tested with fake responses.
- `python-multipart` is a dependency (run `uv sync`).
- The 2 MB CSV limit is checked after the upload is received; cap the request body at the host (D1) and in the app.
- No endpoint lists draft questions; F6 adds `GET /education/questions?review_status=`.
- Unit tests run on SQLite. Until A0 lands, Postgres migrations are not checked in CI.
