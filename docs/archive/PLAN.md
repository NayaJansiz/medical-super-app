# Plan (history up to Thu 3 Dec; schedule superseded)

> **The schedule in this file is replaced by `handoff/MASTER_PLAN.md`**
> (written Tue 15 Dec 2026). Nothing is cut: real services, production-grade
> build, multi-account handoff. This file keeps the history of what was merged
> and the original scope. New work is tracked as batches in MASTER_PLAN.md
> section 7; `handoff/STATE.md` is the baton.

Team: **Naya** (backend, security, AI layer) and **Nadeem** (frontend screens,
end-to-end tests, demo material).

Last verified against `main` on Tue 15 Dec (`73877af`): 868 backend tests pass
(1 skipped), ruff and mypy clean, migrations 0001 to 0010, frontend has 5 pages.
CI does not yet run the Postgres migrations job (A0 not applied).

Rule: a box is ticked only in the PR that merges the work, as exactly `[x]`.
Check progress any time with `make status` (or ask Claude to check the repo).

## Done (verified on main)
- [x] [Both] Foundation: scaffold, CI, AI gateway with mock provider (#3, #4)
- [x] [Naya] Auth backend: users, sessions, roles, seed script (#7)
- [x] [Nadeem] Login and register screens, English and Arabic (RTL), wired to the real API (#5, #6, #9)
- [x] [Naya] Consent, audit log, patient profile, authorization matrix tests (#8, #10)
- [x] [Naya] Appointments backend: doctor profile, availability slots, booking state machine, Jitsi link, double-booking race test (#12, #13)
- [x] [Nadeem] Patient profile and consents screens (#16, #17)
- [x] [Naya] AI safety layer on the mock provider: keyword emergency triage before any model call, safety prompt v1, output filter, citations from a seeded corpus, golden set of 40, prompt-injection tests (#18)
- [x] [Naya] Invoices and payments ledger (#20)
- [x] [Naya] Assistant endpoint `POST /api/v1/assistant/chat` (#21)
- [x] [Naya] Hardening-lite: security headers, CORS, login rate limiting, Postgres trigger making audit_logs append-only (#22)

## Scope (decided Thu 3 Dec by Naya: nothing is cut)
**Must, all today:** invoices; AI assistant with citations, emergency triage and
the "unverified" label; profile, consent, access-log and booking screens;
pharmacy (drug search, alternatives, interaction checker); lab results with
reference ranges; education and quiz; role dashboards; CSV drug import;
clinic staff scoping; real AI provider (mock stays default until the
feasibility test passes); hardening; demo.

**Stretch, after the Must list is merged (still today):** chat, medication
reminders, chronic readings, notifications, file upload, image archive
metadata, branching case. OCR, SMS/push and pgvector only if everything else is done.

**Never cut:** authorization matrix tests, audit log, consent, emergency
escalation tests, the "unverified" label, synthetic-data flags.

Work is split into chunks with handoffs: see `handoff/README.md`.

## Sprint (original Thu 3 Dec schedule, superseded by MASTER_PLAN.md)

### Thu 3 Dec: final day (Replit Core ends)

Merge pipeline (Naya), in this order. Nadeem approves each (TEAM.md).
- [ ] [Naya] Apply the workflow upgrade: `python3 scripts/apply_upgrade.py`, PR, merge (adds the Postgres migrations job to CI)
- [ ] [Both] AI provider feasibility test, VPN off first; fill the table in DECISIONS.md

Backend chunks (Naya, one Claude chat each, details in handoff/NAYA.md).
- [x] [Naya] B1 Lab backend: tests, reference ranges, results, flags
- [x] [Naya] B2 Education and quiz backend
- [x] [Naya] B3 Dashboard counts and CSV drug import
- [x] [Naya] B4 Real AI provider and feasibility script
- [ ] [Naya] B5 Clinic staff scoping
- [ ] [Naya] B6 Care extras: chat, reminders, chronic readings, notifications
- [ ] [Naya] B7 Uploads, image archive metadata, branching case
- [ ] [Naya] B8 Break-it fixes, REAL_DATA guide, tag v0.1.0-demo

Screens (Nadeem), in this order. One small PR each (details in handoff/NADEEM.md).
- [ ] [Nadeem] My access log screen (`/api/v1/audit-logs/me?others_only=true`)
- [ ] [Nadeem] Booking screens (find a doctor, pick a slot, request) and doctor screens (confirm, cancel, complete, video link)
- [ ] [Nadeem] Invoice screens (after billing is merged)
- [ ] [Nadeem] Assistant chat screen (after the assistant endpoint is merged)
- [ ] [Nadeem] Pharmacy screens (search, drug page, interaction checker)
- [ ] [Nadeem] Lab screens (patient, lab staff, doctor)
- [ ] [Nadeem] Education and quiz screens
- [ ] [Nadeem] Role dashboards on the home page
- [ ] [Nadeem] Pharmacist CSV import and admin audit log screens

Wrap-up.
- [ ] [Both] Playwright: one flow, login in Arabic then book an appointment
- [ ] [Both] Break-it session (wrong IDs, no login, bad input); fix findings; full regression green in CI
- [ ] [Naya] "Fill with real data" guide: remove synthetic data, production secrets, hosting, how to add the real AI provider
- [ ] [Nadeem] Demo script, user guide per role, known-limitations list
- [ ] [Both] Verify a clean clone runs on a machine without Replit; tag v0.1.0-demo; freeze main

Exit gate: no critical or high issue open; the demo runs end to end: register,
book, confirm, complete, invoice, ask the assistant, see the access log.

## If the clock forces a cut (SUPERSEDED: see MASTER_PLAN.md critical path and cut line)
Cut in this order, Stretch first, then: 1. hardening-lite except the audit trigger  2. invoice
screens (keep the API)  3. assistant chat screen (keep the API)  4. Playwright
beyond the login check. Never cut anything on the Never cut list.

## Risks
- One day left. The backend is merged (billing, assistant, hardening). No new
  screen has been merged since Sun 29 Nov, so the screens are the main risk.
- AI provider access from Syria is unverified until the feasibility test.
- The reference corpus is synthetic and unverified, and the AI provider is a
  mock. Say so in the demo and in the known-limitations list.
- Unit tests run on SQLite. After the upgrade, CI runs the migrations on real
  Postgres (the `migrations` job). Watch it.
- Nadeem's last merged work is Sun 29 Nov. Push work in progress as a draft PR
  so progress is visible and Naya can unblock early.
