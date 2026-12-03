# Plan: done by Thu 3 Dec

Team: **Naya** (backend, security, AI layer) and **Nadeem** (frontend screens,
end-to-end tests, demo material).

Deadline: Replit Core ends **Thu 3 Dec**. Today is the final day. The scope
below was cut on Thu 3 Dec to what can be finished and verified today.

Last verified against `main` on Thu 3 Dec (`b19b66d`): 452 backend tests pass,
golden set 40/40, ruff and mypy clean.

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

## Demo scope (final)
**Must:** invoices; AI assistant with citations, emergency triage and the
"unverified" label; profile, consent, access-log and booking screens; a
minimum of hardening; demo.

**Cut for the demo (decided Thu 3 Dec, to be built after it):** pharmacy
(drug search and interaction checker), lab results with reference ranges,
education and quiz, dashboard counts, CSV drug import, clinic staff scoping,
pgvector retrieval, real AI provider (mock only until the feasibility test),
radiology and image archive, OCR, SMS and push, doctor-patient chat,
chronic-disease charts, medication reminders, model-based triage, branching
clinical case, lab file upload.

**Never cut:** authorization matrix tests, audit log, consent, emergency
escalation tests, the "unverified" label, synthetic-data flags.

## Sprint

### Thu 3 Dec: final day (Replit Core ends)

Merge pipeline (Naya), in this order. Nadeem approves each (TEAM.md).
- [ ] [Naya] Apply the workflow upgrade: `python3 scripts/apply_upgrade.py`, PR, merge (adds the Postgres migrations job to CI)
- [ ] [Naya] Invoices and payments ledger (billing-backend.zip, 440 tests): PR, wait for the Postgres migrations job, merge
- [ ] [Naya] Assistant endpoint `POST /api/v1/assistant/chat` (after billing is merged, or CI fails at import): PR, merge
- [ ] [Naya] Hardening-lite: security headers, CORS, login rate limiting, Postgres trigger making audit_logs append-only (migration, Nadeem approves)
- [ ] [Both] AI provider feasibility test, VPN off first; fill the table in DECISIONS.md

Screens (Nadeem), in this order. One small PR each.
- [ ] [Nadeem] My access log screen (`/api/v1/audit-logs/me?others_only=true`)
- [ ] [Nadeem] Booking screens (find a doctor, pick a slot, request) and doctor screens (confirm, cancel, complete, video link)
- [ ] [Nadeem] Invoice screens (after billing is merged)
- [ ] [Nadeem] Assistant chat screen (after the assistant endpoint is merged)

Wrap-up (afternoon, no new features after midday).
- [ ] [Both] Playwright: one flow, login in Arabic then book an appointment
- [ ] [Both] Break-it session (wrong IDs, no login, bad input); fix findings; full regression green in CI
- [ ] [Naya] "Fill with real data" guide: remove synthetic data, production secrets, hosting, how to add the real AI provider
- [ ] [Nadeem] Demo script, user guide per role, known-limitations list
- [ ] [Both] Verify a clean clone runs on a machine without Replit; tag v0.1.0-demo; freeze main

Exit gate: no critical or high issue open; the demo runs end to end: register,
book, confirm, complete, invoice, ask the assistant, see the access log.

## If we fall behind today
Cut in this order: 1. hardening-lite except the audit trigger  2. invoice
screens (keep the API)  3. assistant chat screen (keep the API)  4. Playwright
beyond the login check. Never cut anything on the Never cut list.

## Risks
- One day left. Billing, the assistant endpoint and the upgrade are built but
  not merged, and Nadeem's screens depend on them.
- The assistant-endpoint PR fails at import until billing is merged (its
  `main.py` also registers billing). Merge billing first.
- AI provider access from Syria is unverified until the feasibility test.
- The reference corpus is synthetic and unverified, and the AI provider is a
  mock. Say so in the demo and in the known-limitations list.
- Unit tests run on SQLite. After the upgrade, CI runs the migrations on real
  Postgres (the `migrations` job). Watch it.
- Nadeem's last merged work is Sun 29 Nov. Push work in progress as a draft PR
  so progress is visible and Naya can unblock early.
