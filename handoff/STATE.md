# STATE (the baton). Update at the end of every batch.

Last updated: Fri 1 Jan 2027 · 1373 backend tests pass · 161 frontend tests · 11 browser tests in Arabic · migration head: 0014 · live on Render, deployed by hand.
Schedule: `handoff/MASTER_PLAN.md`. Nothing is cut.
Rule: nothing on this board is done until it is merged to `main` and green in CI.

## Batch board (MASTER_PLAN.md section 7 has the detail)
| Batch | Status |
|-------|--------|
| A0, S0, D1, B1 to B4 | Done |
| H1, H2, H3, S1 | Done. H1 still needs held-out emergency phrases written by people |
| F0a, F0b, F1, F2a, F2b, Q1a, F3, F4 | Done. The assistant (F3) is at `/assistant` with no link to it until R1b |
| O1a | Request numbers and logs done. Sentry waits for Naya to decide on an account |
| D2a | Built, not switched on: needs the GitHub secret `RENDER_DEPLOY_HOOK_URL` and one real deploy |
| R1a | Merged (PR 58). Nadeem has not left a review on it, so a look afterwards is welcome. It has a migration: take a Neon branch before the first deploy. Keep `AI_PROVIDER` on `mock` until R1b is live |
| R1b | Merged (PR 65) without a review from Nadeem, so a look afterwards is welcome. Measured on the real model: nothing missed. Still needed: native speakers to correct the phrases. Render settings are in docs/DEPLOY.md |
| V1 | After R1b |
| HC1, HC2, HC3 | Done. HC2 has a migration (0012, one new empty table) and was merged (PR 68) without a review from Nadeem, so a look afterwards is welcome |
| B6b-1 | Done. Has a migration (0013, one new empty table). A clinician must confirm the limits and advice before Gate G3 |
| R2 | Real health topics in the assistant. No migration and no new setting. Needs native Syrian speakers to correct the questions in `retrieval_questions.json`, and a clinician (DEC7) |
| R4 | The assistant remembers the conversation and asks back. No migration, no new setting |
| R5 | The assistant uses the patient's own record when they turn it on. Migration 0014, one new empty table. Still to do: the last check on the real model, see PR |
| R6 | The assistant prepares a reading, a visit or a page, and the patient taps to confirm. No migration, no new setting. Still to do: the check on the real model, see PR |
| R7 | A photo of a lab report: cover the name, check the numbers, then the assistant explains. The photo is not stored. No migration, no new setting. Still to do: the check on the real model, see PR |
| R9 | One page for the doctor from the conversation and the record, to print. Nothing is stored. No migration, no new setting. Still to do: the check on the real model, see PR |
| R8 | To do, in this order (Naya, 1 Jan) |
| B7a | To do, first in v0.2 (Naya, 28 Dec) |
| F6, F7 | To do. Owner: Nadeem, from start to end (Naya, 1 Jan) |
| F5 and the rest of v0.2 | To do, after those |

Also merged on 26 Dec, outside the plan: open sign-up on the demo (PR 60), "doctor" as a choice at sign-up (PR 61), `DEMO_MEDICINES` to load the invented medicines (PR 62).

## Next batch
Lane A: R8, the assistant listens. Measure the speech model first.
Nadeem: F6, then F7.
Lane B: B7a files.
Say in the session log which one you took, so two people do not build the same batch.

## How the screens look (Naya, 26 Dec)
Black panel with heartbeat lines at the top (`NightPanel`), very large type, white pages with beige, plain divided lists. Red only for danger. No green, no candy colours, no rows of cards or chips. New screens follow `HomePage` and `DrugsPage`.

## Contracts frozen for the frontend
Lab, education, dashboard and CSV import are built (B1 to B3); fields as in `docs/archive/NAYA.md`.
- Education served questions carry `source` and `is_synthetic`; responses carry `notice` (additions only).
- Dashboard is a flat object; `average_score` is a percentage 0-100 or null; `clinic_admin` gets `{}` until B5b.
- Import: multipart field `file`; `dry_run` is a QUERY parameter (`?dry_run=false` to save). CSV columns: brand, active_ingredient, strength, form, source (required); manufacturer, indications, contraindications, dose_guidance (optional). Row numbers count the header as row 1.

## Session log (newest first)
2027-01-01 claude R2, R4, R5, R6, R7, R9
2026-12-28 claude R1b, HC1, HC2, HC3, B6b-1
2026-12-26 claude open sign-up, doctor sign-up, DEMO_MEDICINES, plan and this file brought up to date
2026-12-26 claude F0a, F0b, F1, F2a, F2b, Q1a, F3, F4, O1a (without Sentry), D2a (not switched on), R1a
2026-12-25 claude H3 and S1 · 1032 passed, 1 skipped (5 fewer: SESSION_SECRET checks removed) · Postgres tests pass
2026-12-25 claude H1 emergency triage
2026-12-25 claude MASTER_PLAN.md version 2 and H2 · 911 passed, 1 skipped · ruff, mypy, frontend build clean
2026-12-16 claude D1 ticked: live on Render, login verified by owner
2026-12-16 claude D1 code written (not yet deployed) · 894 passed, 1 skipped · ruff and mypy clean · Docker image build NOT tested (no Docker here); frontend build tested with pnpm 9 / Node 20
2026-12-15 claude S0 docs synced · 868 passed, 1 skipped · MASTER_PLAN.md added to handoff/, STATE.md rewritten, PLAN.md and DECISIONS.md updated

## Migration reservations
0011 R1a (`assistant_usage`), merged. Next free number: 0012

0014 R5 (`assistant_record_access`)

## Env var registry (names only; where each is set)
Existing in `.env.example`; add rows as batches add variables.
REGISTRATION_MODE   render:prod  (open since 26 Dec)
DEMO_MEDICINES      render:prod, optional  (`on` adds the invented medicines)
RENDER_DEPLOY_HOOK_URL  github:secrets  (D2a, not set yet)
REGISTRATION_INVITE_CODE  render:prod  (secret; only used in invite mode)
DATABASE_URL        render:prod,staging  github:secrets (migrations job uses a service container)  local:.env
APP_ENV             render:prod,staging  local:.env
AI_PROVIDER         render:prod,staging  local:.env
AI_BASE_URL, AI_MODEL, AI_API_KEY  render:prod,staging  local:.env  (Cloudflare Workers AI)
AI_FALLBACK_BASE_URL, _MODEL, _API_KEY  same, optional
DATABASE_URL_DIRECT render:prod,staging  local:.env  (Neon direct string, migrations only)
PORT                render (set by host)
FRONTEND_DIST       Dockerfile
AI_KILL_SWITCH      render:prod,staging  local:.env
OPENROUTER_API_KEY  render:prod,staging  github:secrets  local:.env  (fallback, not set yet)
JITSI_BASE_URL      render:prod,staging  local:.env
UPLOAD_MAX_MB       render:prod,staging  local:.env

## Open decisions (owner: Naya)
DEC1 Render plan for demo day (default: free, one service, no keep-alive ping) · due before B6b, B7b, D3
DEC3 Email provider that works from your region (default: Resend or Brevo) · due before E1
DEC4 Data region and legal basis for real patient data (default: synthetic only) · due before G3
DEC5 Payments: gateway or staff-confirmed manual (default: manual) · due before E3
DEC6 SMS in scope (default: no)
DEC7 Named clinical reviewer for drug, lab and corpus data (required for G3)
DEC8 Production domain name (default: Render's domain)

## Resume at
(nothing split)

## Blockers / notes
- AI provider access from Syria is untested. Mock stays default until `uv run python scripts/feasibility.py` passes against the live APIs (Naya runs it, VPN off). Real providers have only been tested with fake responses.
- `python-multipart` is a dependency (run `uv sync`).
- The 2 MB CSV limit is checked after the upload is received; cap the request body at the host (D1) and in the app.
- No endpoint lists draft questions; F6 adds `GET /education/questions?review_status=`.
- Unit tests run on SQLite. The CI `migrations` job runs the migrations and race tests on Postgres.
