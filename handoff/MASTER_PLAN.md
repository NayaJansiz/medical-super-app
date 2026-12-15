# MASTER PLAN: real services, production-grade build, multi-account handoff

Repo: github.com/NayaJansiz/medical-super-app · Hosting: Render (app) + Neon (Postgres)
Written Tue 15 Dec 2026 against `main` @ `73877af` (868 backend tests pass, 1 skipped; ruff and mypy clean; migrations 0001..0010; frontend has 5 pages).
This file replaces the schedule in PLAN.md. STATE.md stays the baton. Put this file at `handoff/MASTER_PLAN.md`.

---

## 0. Ground rules (read once, apply always)

1. **Real services, real code paths.** Every external dependency (AI, embeddings, email, push, OCR, storage, video, monitoring) is wired to a real provider and verified against the live API at least once. Mocks remain only as test doubles and as an emergency fallback behind a switch. Nothing ships "working" because a mock passed.
2. **Real services is not real patient data.** Until the Gate G3 checklist (section 9) is signed off, the database holds `is_synthetic=True` data only. Real AI, email and push are tested with synthetic people.
3. **Safety list never moves:** authorization matrix tests, audit log, consent, emergency escalation tests, the "unverified" label, `is_synthetic`. A batch that weakens any of these is rejected.
4. **A box is ticked only in the PR that merges the work,** as exactly `[x]`. Nothing is "done" until merged to `main` and green in CI.
5. **One batch = one chat = one PR,** about 400 changed lines. If a batch grows past that, stop and split it in STATE.md.
6. **Failing test first** for every bug fix. No "fixed" without a test that failed before.
7. **No secrets in the repo, ever.** The repo is public. Keys live in Render env vars, GitHub Actions secrets and each developer's local `.env`.

---

## 1. Definition of done (every batch)

- [ ] `make check` green: ruff, ruff format, mypy, pytest, `pnpm --dir frontend build`. State the test count in the PR.
- [ ] New code has tests: happy path, validation, authorization matrix, IDOR (wrong id returns 404, wrong role returns 403), and the error shape `{error:{code,message,details}}`.
- [ ] Migrations are hand-checked, reversible, and pass the CI `migrations` job on Postgres (up, `alembic check`, down, up).
- [ ] Every new string exists in `en.json` and `ar.json`. Arabic is checked in RTL.
- [ ] Anything unverified shows `<UnverifiedBadge />`. Medical screens show `<DemoNote />` while data is synthetic.
- [ ] No PII or medical content in logs. Audit rows written for reads of other people's records.
- [ ] Docs touched when behavior changed: SCHEMA.md, DECISIONS.md, `.env.example` (names only), STATE.md.
- [ ] One commit message line: `feat: ...`, `fix: ...`, `test: ...`, `docs: ...`, `chore: ...`.

---

## 2. Real services map

Each row is a batch deliverable. "Verify" means check availability, signup, billing and limits from your location with the VPN off before depending on it. Free-tier limits change; confirm on the provider's page the day you build.

| Capability | Provider (first choice) | Fallback | Env vars (names only) | How it is tested |
|---|---|---|---|---|
| App hosting | Render web service (Docker) | VPS + Docker Compose + Caddy | `APP_ENV=production` | Deploy smoke test hits `/health` and `/api/v1/...` |
| Database | Neon Postgres, pooled connection string, `sslmode=require` | Render Postgres (paid) or any managed Postgres | `DATABASE_URL` | CI migrations job; staging uses a Neon branch |
| LLM answers | Gemini (primary), Groq (secondary) | OpenRouter, then the mock behind `AI_KILL_SWITCH` | `AI_PROVIDER`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `AI_KILL_SWITCH` | Recorded-response contract tests in CI; live smoke test via manual workflow; golden set run against the live model |
| Embeddings and retrieval | A real embedding API (provider chosen in R2) + pgvector on Neon | Keyword retrieval (exists today) | `EMBEDDING_PROVIDER`, `HF_API_KEY` or the chosen key | Retrieval recall test on a labeled question set |
| Transactional email | Resend or Brevo (verify signup from your country) | Any SMTP provider | `EMAIL_PROVIDER`, `EMAIL_API_KEY`, `EMAIL_FROM` | Contract tests with recorded responses; live send to a test inbox in the smoke workflow |
| Push and in-app notifications | Web Push (VAPID keys, free), in-app table | Email only | `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` | Unit tests plus a manual device check |
| SMS | Only if a provider works from your region and budget allows | Skip: use email and push | `SMS_*` | Decision D6 |
| Video visits | Jitsi: `meet.jit.si` or a hosted Jitsi (verify terms for public use) | Self-hosted Jitsi | `JITSI_BASE_URL` | Link-format tests (exist); manual call check |
| File storage | Postgres (bytea), 5 MB cap, PDF/PNG/JPG only (Render's disk is wiped on every deploy) | S3-compatible bucket (verify provider) | `UPLOAD_MAX_MB` | Upload, download, IDOR, magic-byte tests |
| OCR / text extraction | Tesseract (with Arabic data) and pdfplumber in the container | A hosted OCR API | `OCR_ENABLED` | Fixture PDFs and images; extracted values always need human confirmation |
| Payments | **Decision D5.** Default: the existing invoice and payments ledger with staff-confirmed manual payments | A real gateway, only if one works for your business entity and region | `PAYMENT_*` | Ledger invariants tests |
| Error tracking | Sentry (free developer tier, verify) | Render logs | `SENTRY_DSN` | Test event reaches the dashboard; scrubber test proves no PII |
| Uptime monitoring | UptimeRobot or Better Stack (5-10 min ping; also stops free-tier idle spin-down) | GitHub scheduled workflow | none | Alert fires on a deliberate outage |
| Backups | Neon point-in-time restore (verify window on your plan) plus a nightly encrypted dump to private object storage | Manual dumps | `BACKUP_*` | **Restore drill** into a Neon branch, documented |
| Drug data | Real formulary data you hold the rights to (see DATA1), reviewed by a pharmacist | CSV import (exists) | none | Import tests plus pharmacist verification workflow |
| Medical knowledge corpus | Licensed or openly licensed sources, license recorded per document | Synthetic corpus (flagged) | none | Retrieval and citation tests |

Warnings that apply across the table:
- **Public repo, public artifacts.** GitHub Actions artifacts on a public repo can be downloaded by anyone. Never upload database dumps or real logs as artifacts.
- **Third-party AI sees what you send.** The gateway must send no names, emails, phone numbers, ids, dates of birth or free-text identifiers to any model. Redaction is tested (R1).
- **Render free web services** spin down after 15 minutes idle (about a minute to wake) and have an ephemeral filesystem. Fine for development; for demo day use a ping monitor or the cheapest paid instance.

---

## 3. Environments

| Env | Where | Data | AI | Deploys |
|---|---|---|---|---|
| local | developer machine or Codespace | synthetic | mock by default, live when `.env` has keys | manual |
| CI | GitHub Actions | synthetic, SQLite unit tests plus Postgres migrations job | recorded responses only (no keys in PR builds) | every PR |
| staging | Render service + Neon branch | synthetic | live providers | auto on merge to `main` |
| production | Render service + Neon main branch | synthetic until Gate G3, then real | live providers | manual promote, tag-based |

Secrets: separate keys per environment. Rotate a key immediately if it appears in a log, chat or commit.

---

## 4. Engineering standards (the senior checklist)

**Backend**
- Module shape: models, schemas, service, router, same as `backend/app/modules/records/`. Routers are thin; rules live in services.
- Authorization is server-side and tested as a matrix (role x endpoint x ownership). Route guards in the frontend are convenience only.
- Money, medical values and timestamps: exact types (Decimal, timezone-aware UTC). Flags computed on the server.
- Idempotency and races: booking, payment and quiz submit have concurrency tests.
- Timeouts, one retry, and a circuit breaker on every external call. A provider outage degrades to a clear error or the fallback, never a hang.
- Rate limits on login, assistant, uploads and email sending. Behind Render's proxy the limiter must see the real client IP (`--proxy-headers`, trusted-proxy check, tested).
- Request body size caps at the proxy and in the app, including CSV and file uploads.
- Structured logs with a request id; log levels; no bodies, no tokens, no PII.
- Health: `/health` (liveness) and `/ready` (database reachable, migrations at head).

**Database**
- Alembic only; never edit applied migrations. Migration numbers are reserved in STATE.md before use (section 6) to avoid collisions between accounts.
- Indexes on every foreign key and every list filter. Check slow queries on the larger seed.
- Neon notes: use the pooled connection string, `pool_pre_ping`, short pool recycle, expect a cold start after idle.
- Audit table append-only trigger stays (migration 0007); test on Postgres.

**Frontend**
- TypeScript strict; API types in `frontend/src/api/types.ts` mirror the backend contracts; one typed client.
- States for every screen: loading (skeleton), empty, error (show `error.message`), 401 (to login), 403, 404, 409, 429.
- Accessibility: keyboard, focus order, labels, contrast, `lang` and `dir` switching; axe checks in Playwright.
- Performance: route-level code splitting, bundle budget, Lighthouse run on the main flows.
- Arabic: RTL layout, logical CSS properties, numerals and dates formatted for the locale, medical terms reviewed by a native speaker.

**Testing pyramid**
1. Unit and service tests (pytest) for rules, scoring, flags, state machines. Table-driven for boundaries.
2. API and matrix tests for every role x endpoint, plus IDOR.
3. Contract tests for external services using recorded real responses (scrubbed), so CI needs no keys.
4. Live smoke tests (manual and nightly workflow, using GitHub secrets) that call each real provider once.
5. AI evaluation: golden set (40 today, grow to 150+) incl. emergencies, prompt injection, citation faithfulness. Run on the mock in CI and on the live model in the nightly workflow; thresholds are gates.
6. End-to-end (Playwright): Arabic login, booking to invoice, pharmacy check, quiz, assistant emergency banner.
7. Security: dependency audit (exists as an informational job), OWASP ZAP baseline against staging, secrets scan in CI.
8. Load: a small k6 or Locust run (login, search, assistant) to find the first bottleneck on free tiers.

**Security baseline**
- Passwords hashed with a modern algorithm; password policy; lockout after repeated failures; session list and revoke.
- Email verification and password reset (E1). TOTP two-factor for doctor, pharmacist, lab_staff, clinic_admin, super_admin (E2).
- CSP, HSTS, no-sniff, frame-deny (security headers exist; verify CSP in production).
- CSRF stance documented (SameSite=lax cookies plus origin check on state-changing requests).
- Uploads: size, type, magic bytes, never served inline from user-controlled names, access only by owner and consented roles.

---

## 5. Multi-account handoff system (how work moves between Claude accounts)

GitHub is the shared memory. Claude accounts share no chats or memory, so every batch ends by writing `handoff/STATE.md` and every new chat starts by reading it.

### 5.1 Token discipline
- A new chat reads only what its card lists under "Paste these". Do not paste the whole repo.
- **Cost classes:** S = one small file group, one test file; M = a module or a screen with tests; L = avoid, split it.
- Frontend batches are cheap to read (STATE.md, `client.ts`, `types.ts`, one existing page). Backend batches are heavier (AGENTS.md, SAFETY_RULES.md, SCHEMA.md, a reference module, its matrix test).
- Ask for changed files in full and nothing else. No option lists, no re-explaining files, answers under 10 lines outside code.
- **Stop rule:** at about 70% of the account's usage limit, finish the current file, run or state the check result, update STATE.md, and stop. The next account resumes from STATE.md. Never start a new batch in a nearly exhausted account.
- Prefer finishing a batch in one account. If a batch must split, split at a file boundary and record the exact next step in STATE.md "Resume at".

### 5.2 Lanes (run in parallel with two or three accounts)
| Lane | Owns | Rule |
|---|---|---|
| A: Backend | `backend/`, migrations, backend tests | Freezes the contract in the batch card before the frontend lane builds against it |
| B: Frontend | `frontend/`, Playwright | Builds against `VITE_USE_MOCK=true` until the backend PR merges; changes to `types.ts` only through a draft PR that tags lane A |
| C: Platform and data | Dockerfile, CI, Render, Neon, observability, datasets, docs | Touches no module logic |

If you are a single person, run lanes in sequence in the section 7 order and still keep one PR per batch.

### 5.3 Conflict avoidance
- **Migration reservations:** before writing a migration, add a line to STATE.md "Migration reservations" (`0011 B5a`). Next free number is the one after the last reservation.
- **One writer per STATE.md row:** each batch edits only its own row plus the "Session log" and "Next batch" lines. Rebase STATE.md before pushing.
- **Branch names:** `lane-a/B5a-organizations`, `lane-b/F3-assistant`, `lane-c/D1-deploy`.
- **No shared-file rewrites:** if a batch needs to change a shared file (`main.py`, `App.tsx`, router registry), make the smallest possible edit and note it in the PR.
- Uploading to GitHub: the dot-folder rule applies (web upload skips folders starting with `.`; use `_dot/` plus `scripts/apply_upgrade.py`, or push from Git).

### 5.4 START PROMPT (paste into a fresh Claude chat)
```
Repo: github.com/NayaJansiz/medical-super-app (clone it if you can run code).
Read in this order: handoff/STATE.md, AGENTS.md, CONVENTIONS.md, SAFETY_RULES.md,
handoff/MASTER_PLAN.md sections 0, 1 and 4, then the batch card named in
STATE.md "Next batch". Do ONLY that batch. Low token mode.
Real services are required: do not leave a mock where the card says live.
Run `make check` before you finish. At about 70% of usage, finish the current
file, update STATE.md "Resume at", and stop.
```
If the chat cannot clone, paste the files in the card's "Paste these" line.

### 5.5 END CHECKLIST (last thing in every batch)
- [ ] `make check` green; test count stated
- [ ] PLAN.md and this file's box ticked as exactly `[x]` in the merging PR
- [ ] `handoff/STATE.md`: batch status, test count, migration head, next batch, blockers, env vars added, decisions needed
- [ ] DECISIONS.md and SCHEMA.md updated if changed
- [ ] Output: changed files in full, same paths as the repo, one commit line, uploaded as one PR

### 5.6 STATE.md template additions
```
## Session log (newest first)
<date> <account> <batch> <result> <tests> <notes>

## Migration reservations
0011 B5a (organizations)  ...

## Env var registry (names only; where each is set)
GEMINI_API_KEY  render:prod,staging  github:secrets  local:.env

## Open decisions
D1..Dn with owner and due date

## Resume at
<exact file and next step, only if a batch was split>
```

---

## 6. Decisions needed from you (owner: Naya)

| ID | Decision | Default if undecided |
|---|---|---|
| D1 | Render plan for demo day: free + ping monitor, or cheapest paid instance | Free + ping; paid for the demo week |
| D2 | Primary and secondary AI provider after the feasibility test from your location | Gemini primary, Groq secondary, mock only as kill-switch fallback |
| D3 | Email provider that works from your region | Resend or Brevo, whichever signs up |
| D4 | Data region and legal basis for real patient data (where the Neon project lives; which law applies) | Synthetic only until decided |
| D5 | Real payment gateway or staff-confirmed manual payments | Manual payments on the ledger |
| D6 | SMS in scope or not | Not in scope |
| D7 | Who clinically reviews the drug data, lab ranges and knowledge corpus | Required before Gate G3; no reviewer, no real data |
| D8 | Domain name for production | Render's default domain until chosen |

---

## 7. Batches (execution order)

Legend: size S/M, lane A/B/C, "Depends" lists batches that must be merged first. Tick `[x]` only in the merging PR.

### Phase 0: ground work (by hand, plus one small Claude batch)
- [ ] **A0** (Naya by hand, no Claude, S) `python3 scripts/apply_upgrade.py`, PR, merge; set the branch ruleset (required checks `backend` and `frontend`); enable Dependabot; create Neon project and Render account; add keys to a password manager. Delivers: CI with the Postgres migrations job, CODEOWNERS active.
- [x] **S0** (C, S) Sync docs to reality: STATE.md (B1..B4 merged, 868 tests, head 0010), PLAN.md header and boxes, DECISIONS.md (cut list superseded: nothing is cut; real services policy). Add the registries from 5.6. Paste: STATE.md, PLAN.md, DECISIONS.md.

### Phase 1: platform (gets you a live URL, then keeps it honest)
- [ ] **D1 Deploy to Render + Neon** (C, M, depends A0). Multi-stage Dockerfile (build frontend with pnpm, run uvicorn); FastAPI serves `frontend/dist` with SPA fallback and cache headers; `uvicorn --proxy-headers`; `alembic upgrade head` at start; startup checks that refuse to boot without `SESSION_SECRET`, `DATABASE_URL`, or with `APP_ENV` unset; `/ready`; `render.yaml`; Neon pooled URL, `pool_pre_ping`; `docs/DEPLOY.md` with exact click-path and env table. Tests: startup-check unit tests, static-serving test, `/ready`. Acceptance: live URL, register and login work over HTTPS, Secure cookie set.
- [ ] **D2 CI/CD** (C, M, depends D1). Deploy staging on merge to `main`; manual promote to production; post-deploy smoke test; secrets scan; ZAP baseline against staging (informational at first); nightly live-smoke workflow (`workflow_dispatch` + schedule) that uses repo secrets and never runs on forked PRs.
- [ ] **O1 Observability** (A+C, M, depends D1). Request-id middleware, structured JSON logs, Sentry with a PII scrubber (tested), uptime monitor, an `/admin/system` page for super_admin (version, migration head, provider status, kill-switch state).

### Phase 2: real AI (the part that must not be fake)
- [ ] **R1 Live providers and PII safety** (A, M, depends D1). Run `scripts/feasibility.py` against live Gemini and Groq; fill the DECISIONS.md table. Record scrubbed real responses as fixtures; contract tests parse them. Gateway: redaction of identifiers before any model call (tested with names, emails, phones, ids, dates, Arabic and English); per-user daily cap; circuit breaker; provider order from env; kill switch honored everywhere. Live smoke test calls each provider once. `AI_PROVIDER=gemini` in staging.
- [ ] **R2 Real retrieval (pgvector)** (A, M, depends R1). Embeddings through a real provider; `corpus_documents` and `corpus_chunks` with source, license, language, review status, `is_synthetic`; ingestion script; hybrid retrieval (vector plus keyword); citations carry document id and chunk. Test with a labeled question set: recall at k, and "no citation means unverified". Keep the keyword retriever as fallback.
- [ ] **R3 AI evaluation harness** (A, M, depends R1, R2). Grow the golden set to 150+ (emergencies in Arabic and English, injection attempts, dose questions, out-of-scope, citation faithfulness). Judge rules are code, not vibes. CI runs it on the mock; the nightly workflow runs it live and fails below thresholds (emergency escalation must be 100%). Emergency triage stays keyword-first, before any model call.
- Rule for all AI answers: real model output stays `unverified: true` unless every claim cites a reviewed corpus chunk; the notice text is always shown; the output filter blocks doses, diagnoses and prescriptions.

### Phase 3: frontend (lane B; builds against the frozen contracts)
- [ ] **F0 Foundation** (B, M). `UnverifiedBadge`, `DemoNote`, nav shell with role-based menu, toast system, error boundary, skeletons, empty states, typed client error handling (401, 403, 404, 409, 429), design tokens and a11y baseline. Vitest + Testing Library set up; first component tests.
- [ ] **F1 Access log and patient booking** (B, M, depends F0). `/audit-logs/me?others_only=true`; find a doctor, pick a slot, request, my appointments, cancel.
- [ ] **F2 Doctor screens and invoices** (B, M, depends F1). Profile, slots, confirm, cancel, complete, video link; create invoice after completion, list, pay, ledger.
- [ ] **F3 Assistant chat** (B, M, depends F0, R1). Emergency banner red and first, answer, citations list, unverified badge, notice, loading and failure states, kill-switch message.
- [ ] **F4 Pharmacy** (B, M). Search, drug page, alternatives, interaction checker (2-10 drugs); never show a dose unless `dose_guidance` is returned.
- [ ] **F5 Lab** (B, M). Patient table with flags, lab staff entry and confirm, doctor view with consent.
- [ ] **F6 Education and quiz** (A small + B, M). Backend: add `GET /education/questions?review_status=` for doctor and super_admin (needed by the review screen), with matrix tests. Frontend: courses, lectures, quiz run, review, history, draft and review screens.
- [ ] **F7 Dashboards, CSV import, admin audit** (B, M). Role dashboards from `GET /dashboard`; pharmacist dry-run-first import; admin audit table with filters and pagination.

### Phase 4: backend completion with real services (lane A)
- [ ] **E1 Email: verify, reset, notify** (A, M, depends D2). Real provider, templates in English and Arabic, verification before first login for non-demo accounts, password reset with single-use expiring tokens, rate-limited, never reveal whether an email exists. Contract tests plus a live send in the smoke workflow.
- [ ] **E2 Auth hardening** (A, M). TOTP two-factor for staff roles with recovery codes, account lockout with backoff, session list and revoke, password policy, admin "force logout". Full matrix tests.
- [ ] **B5a Organizations and memberships** (A, M). Tables, migration, clinic_admin role, staff management scoped to own organization.
- [ ] **B5b Scoping** (A, M, depends B5a). `organization_id` on doctors and invoices; clinic_admin lists own-clinic doctors and invoices, never patient records; dashboard for clinic_admin. Matrix: clinic A admin vs clinic B data returns 404.
- [ ] **B6a Chat and notifications** (A, M, depends E1). Appointment-thread messages (two parties only, rate limited, content never in logs), in-app notifications, email notification triggers, Web Push with VAPID.
- [ ] **B6b Reminders and chronic readings** (A, M, depends B6a). Medication reminders and adherence logs (patient own), chronic readings (glucose, bp, weight; own plus consented doctor), scheduled sender (a Render cron or an app scheduler, chosen in the PR).
- [ ] **B7a Files** (A, M). Upload to Postgres (5 MB, pdf/png/jpg, magic-byte check), private download, owner plus consent access, audit, lab file attach.
- [ ] **B7b OCR, imaging metadata, branching case** (A, M, depends B7a). Tesseract (Arabic and English) and pdfplumber extraction into a **draft** result that a lab staff member must confirm; imaging study metadata; cases and case nodes for students. Check memory on the Render instance size before enabling OCR.
- [ ] **E3 Payments** (A, M, depends D5). Manual-payment confirmation flow on the ledger with invariants tests (no negative balance, no double pay, void rules), or a real gateway if D5 chose one (webhook signature verification, idempotency keys, replay tests).

### Phase 5: real data (lane C, blocks Gate G3)
- [ ] **DATA1 Drug dataset** (C, M, depends D7). Source real formulary data you may legally use (local formulary, open sources); map to the CSV import; imported rows start `unverified`; pharmacist verification workflow and audit; provenance column (`source`, `source_date`). Interaction data: document the source and its license; an unreviewed interaction list must not present as verified.
- [ ] **DATA2 Lab reference ranges** (C, M, depends D7). Ranges with citations, sex and age bands, critical thresholds, reviewed by a clinician; boundary-value tests exist (B1) and are extended with the real values.
- [ ] **DATA3 Knowledge corpus** (C, M, depends R2, D7). Ingest licensed or openly licensed documents in English and Arabic with license, source URL, date and reviewer recorded; only `published` documents are retrievable in production.

### Phase 6: quality and hardening
- [ ] **Q1 Playwright** (B, M, depends F1..F3). Flows: Arabic login then book; booking to invoice; assistant emergency banner; pharmacy interaction check; quiz run. axe accessibility assertions on each page. Runs in CI against a seeded Postgres.
- [ ] **Q2 Performance and accessibility pass** (B, M). Lighthouse targets (performance and accessibility at or above 90 on the main flows), bundle budget, image and font handling, RTL regression screenshots.
- [ ] **Q3 Security review** (A+C, M). OWASP ASVS-lite checklist walked and recorded; ZAP findings triaged; CSP tightened; dependency audit clean of high and critical; secrets scan; role-swap and IDOR sweep; upload abuse tests; header and cookie review in production.
- [ ] **Q4 Load and resilience** (C, S). k6 or Locust: login, drug search, assistant. Record where Render free and Neon free bottleneck. Chaos checks: provider timeout, database cold start, kill switch on.
- [ ] **Q5 Break-it session** (A+B, M). Wrong ids, no login, bad input, role swaps, huge bodies, Arabic and emoji input, double submits. Every finding gets a failing test first, then a fix.

### Phase 7: polish ("professional, awesome")
- [ ] **P1 Design and experience** (B, M). Cohesive visual system, dark mode, mobile-first layouts, printable lab results and invoices (print styles), friendly empty states, micro-interactions where they help comprehension, a clear emergency experience in the assistant.
- [ ] **P2 Demo experience** (A+B, M). One-click demo logins per role (demo environment only, behind `APP_ENV`), seeded storylines (a patient with abnormal labs, a risky drug pair, a booking to invoice), admin "reset demo data", guided tour on first login.
- [ ] **P3 Trust pages** (B, S). Disclaimer, privacy notice, terms, "how the assistant works", known limitations, version and data-status footer.

### Phase 8: release
- [ ] **B8 Release** (Both, M). Regression green in CI on Postgres; clean-clone run on a machine without Replit (documented in `docs/DEPLOY.md`); `docs/REAL_DATA.md` (remove synthetic data, production secrets, rotation, backups, restore drill, adding or changing an AI provider); user guide per role; demo script; known-limitations list; restore drill performed and logged; tag `v0.1.0`; freeze `main` except fixes.

### Critical path and cut line
`A0 → S0 → D1 → F0 → F1 → F2 → F3 (needs R1) → F4 → F5 → F6 → F7 → Q1 → B8`
Run R1 to R3 and E1 to E2 in parallel in lane A while lane B builds screens.
If time forces a cut, cut from the end of Phase 4 backwards (B7b, B7a, B6b, B6a, B5b, B5a), then P2, then Q4. Never cut: R1, R3 emergency tests, E2 for staff roles, Q3, D1, backups.

---

## 8. Account rotation schedule (template)

Fill this table at the start; rotate when an account nears 70%.

| Slot | Account | Lane | Batch | Status |
|---|---|---|---|---|
| 1 | acct-1 | C | S0, D1 | |
| 2 | acct-2 | B | F0 | |
| 3 | acct-3 | A | R1 | |
| 4 | acct-1 (reset) | A | R2 | |
| 5 | acct-2 | B | F1, F2 | |

Rules: each row = one batch; each account runs at most one batch at a time; after each batch the next account's first action is reading STATE.md.

---

## 9. Gates

**G1: Live in staging** (after D1, D2, O1): HTTPS URL, health and ready checks, Sentry receiving events, uptime monitor alerting.

**G2: Real AI proven** (after R1 to R3): live providers pass the golden set at thresholds, emergency escalation 100%, redaction tests pass, kill switch tested, citations resolve to real corpus chunks.

**G3: Real patient data allowed** (all must be true; nothing here is a legal opinion, get proper advice):
- [ ] D4 decided and documented: legal basis, data region, retention and deletion policy
- [ ] D7: named clinical reviewer; drug, lab and corpus data reviewed and marked verified
- [ ] Provider terms reviewed for health data; redaction verified; no identifiers sent to models
- [ ] E1, E2, Q3 complete; no critical or high issue open
- [ ] Backups running and a restore drill passed
- [ ] Incident plan: who is paged, how to flip the kill switch, how to rotate keys, how to notify users
- [ ] `docs/REAL_DATA.md` executed on a staging copy

**G4: Release v0.1.0** (B8): demo runs end to end (register, book, confirm, complete, invoice, ask the assistant with live AI, see the access log, lab results, quiz), regression green, docs complete.

---

## 10. Skills this build needs (and where each is covered)

| Skill | Where it shows up |
|---|---|
| API and domain design, state machines | Appointments, billing, education, scoping batches |
| Authorization and threat modeling | Matrix tests, B5, Q3, G3 |
| Database design and migrations on Postgres | Every migration, D1, Neon notes |
| LLM engineering and evaluation | R1 to R3, safety layer, golden sets |
| Retrieval and embeddings | R2, DATA3 |
| Clinical safety and data governance | Safety list, DATA1 to DATA3, G3 |
| Frontend engineering, i18n and RTL, a11y | F0 to F7, Q1, Q2, P1 |
| DevOps: containers, CI/CD, secrets | D1, D2, A0 |
| Observability and incident response | O1, G3 runbook |
| Testing strategy | Section 4 pyramid |
| Security engineering | E1, E2, Q3, uploads |
| Technical writing and product thinking | Demo script, guides, trust pages, limitations |

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| A provider is unreachable or blocked from your region | Feasibility first (R1); provider order in env; fallback chain; kill switch |
| Free-tier limits (AI quotas, Render spin-down, Neon storage) | Per-user caps, ping monitor, Neon storage watch, paid instance for demo week |
| Hallucinated medical content | Triage before model, citations, output filter, unverified label, evaluation gates |
| Sending identifiers to third-party models | Redaction in the gateway, tested, plus G3 review |
| Lost work between accounts | STATE.md baton, one PR per batch, session log, "Resume at" |
| Migration collisions | Reservations in STATE.md; CI migrations job |
| Screens lag behind the backend again | Lane B starts at F0 immediately; frontend batches have the cheapest token cost |
| Real data enters before review | Gate G3; `is_synthetic` enforced; production seeds blocked without explicit flag |
