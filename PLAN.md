# Plan: done by Thu 3 Dec

Team: **Naya** (backend, security, AI layer) and **Nadeem** (frontend screens,
end-to-end tests, demo material).

Deadline: Replit Core ends **Thu 3 Dec**. There is no buffer day left, so
Thursday is the final day and the cut order below is binding.

Last verified against `main` on Sun 29 Nov: CI green, 372 backend tests pass,
ruff and mypy clean, migrations run up, down and up on SQLite.

Rule: a box is ticked only in the PR that merges the work, as exactly `[x]`.
Check progress any time with `make status` (or ask Claude to check the repo).

## Done (verified on main)
- [x] [Both] Foundation: scaffold, CI, AI gateway with mock provider (#3, #4)
- [x] [Naya] Auth backend: users, sessions, roles, seed script (#7)
- [x] [Nadeem] Login and register screens, English and Arabic (RTL), wired to the real API (#5, #6, #9)
- [x] [Naya] Consent, audit log, patient profile, authorization matrix tests (#8, #10)
- [x] [Naya] Appointments backend: doctor profile, availability slots, booking state machine, Jitsi link, double-booking race test (#12, #13)

## Demo scope
**Must:** invoices; drug search with interaction checker and "unverified"
labels; lab results with reference-range flags; AI assistant (citations,
keyword emergency triage, golden set, mock provider); quiz with only
published questions; profile, consent, access-log and booking screens;
hardening; demo.

**Should:** CSV drug import with error report; clinic staff scoping;
dashboard counts; pgvector retrieval.

**Cut (after the demo):** radiology and image archive, OCR, SMS and push,
doctor-patient chat, chronic-disease charts, medication reminders,
model-based triage, branching clinical case, lab file upload.

**Never cut:** authorization matrix tests, audit log, consent, emergency
escalation tests, the "unverified" label, synthetic-data flags.

## Sprint

### Sun 29 Nov (today)
- [ ] [Naya] Apply the workflow upgrade: `python3 scripts/apply_upgrade.py`, PR, merge (adds the Postgres migrations job to CI)
- [ ] [Naya] Invoices and payments ledger, thin: invoice for a completed appointment, mark paid (cash), list for patient and doctor; authorization matrix; audit
- [ ] [Nadeem] Patient screens: profile, consents (grant, revoke, list), my access log, English and Arabic. Open a draft PR today even if unfinished
- [ ] [Both] AI provider feasibility test, VPN off first; fill the table in DECISIONS.md

Exit gate: the invoice flow works through the API; the patient screens are visible in a PR.

### Mon 30 Nov
- [ ] [Naya] AI safety layer on the mock provider: keyword emergency triage before any model call, safety prompt v1, blocked outputs, disclaimers, golden set of 40 with a runner, prompt-injection test
- [ ] [Naya] Answers with citations from a small seeded corpus (keyword retrieval; pgvector only if embeddings work from Syria)
- [ ] [Nadeem] Booking screens (find a doctor, pick a slot, request) and doctor screens (confirm, cancel, complete, video link)

Exit gate: 100% of emergency cases escalate; a patient books and a doctor confirms from the UI.

### Tue 1 Dec
- [ ] [Naya] Pharmacy backend: drugs with source and verification status, 20 to 30 fake drugs, interaction rules and checker, alternatives (same ingredient and strength)
- [ ] [Nadeem] Invoice screens; pharmacy search and interaction-check screens

Exit gate: known-pair test passes (A+B severe, A+C none); nothing unverified is shown as fact.

### Wed 2 Dec
- [ ] [Naya] Lab backend: reference ranges by age and sex, high/low flags at boundaries, manual result entry
- [ ] [Naya] Education backend, thin: question bank (draft, reviewed, published), quiz scoring, only published questions reach students
- [ ] [Naya] Hardening: login rate limiting, CORS, security headers, Postgres trigger making audit_logs append-only, dependency audits
- [ ] [Nadeem] Lab results screen, quiz screen, assistant chat screen

Exit gate: flags are correct at the boundaries; a student finishes a quiz.

### Thu 3 Dec: final day (Replit Core ends)
- [ ] [Both] Playwright: login in Arabic, booking, quiz
- [ ] [Both] Break-it session (wrong IDs, no login, bad input); fix findings; full regression green in CI
- [ ] [Naya] "Fill with real data" guide: remove synthetic data, CSV import, production secrets, hosting
- [ ] [Nadeem] Demo script, user guide per role, known-limitations list
- [ ] [Both] Verify a clean clone runs on a machine without Replit; tag v0.1.0-demo; freeze main

Exit gate: no critical or high issue open; the demo runs end to end.

## If we fall behind
Cut in this order: 1. education  2. lab entry screen (keep ranges and flags in
the API)  3. dashboard counts, CSV import, clinic scoping  4. pharmacy
alternatives. Never cut anything on the Never cut list.

## Risks
- Four and a half working days for five backend modules, hardening and about
  eight screens. Every Naya backend item reuses the patterns in the repo
  (docs/MODULE_CHECKLIST.md), and Nadeem's screens depend on the API contract.
- AI provider access from Syria is unverified until the feasibility test.
- Nadeem's last visible commit is Fri 27 Nov. Push work in progress daily as a
  draft PR so progress is visible and Naya can unblock early.
- Unit tests run on SQLite. After the upgrade, CI runs the migrations on real
  Postgres (the `migrations` job). Watch it.
