# Naya: backend chunks (each = one Claude chat on any account)

Pattern for every module: copy `backend/app/modules/records/` shape (models,
schemas, service, router), migration by hand-checked Alembic, seed rows with
`is_synthetic=True`, tests = happy path + validation + authorization matrix
+ IDOR. See docs/MODULE_CHECKLIST.md. Next migration number after B1 is 0010.

## P0 (by hand, no Claude needed)
1. `python3 scripts/apply_upgrade.py`, PR, merge (adds the Postgres migrations CI job).
2. Merge in order: #19 assistant, then everything open. Nadeem approves.
3. Feasibility test with VPN off (script arrives in B4); fill the DECISIONS.md table.

## B1 Lab backend: DONE (bundle 2, 713 tests)
Migration 0009. Tables `lab_tests`, `reference_ranges`, `lab_results`.
Contract (Nadeem builds against this):
- `GET  /api/v1/lab/tests` patient, doctor, lab_staff, super_admin: catalogue + ranges
- `POST /api/v1/lab/results` lab_staff: `{patient_email, test_id, value, sex, age_years, taken_at}`; flag computed server-side (`low|normal|high|critical_low|critical_high|unknown`); saved unconfirmed
- `POST /api/v1/lab/results/{id}/confirm` lab_staff, super_admin
- `GET  /api/v1/lab/results/entered` lab_staff: what I entered
- `GET  /api/v1/patients/me/lab-results` patient: own, confirmed only
- `GET  /api/v1/patients/{patient_id}/lab-results` doctor with active records:read consent: confirmed only; audited
Every result carries `is_synthetic`, `unverified: true` until confirmed, and a notice.

## B2 Education + quiz backend (next)
Goal: courses, lectures, question bank, quizzes with server-side scoring.
Tables: courses, lectures, tags, questions (options JSON, correct, explanation,
source, difficulty 1-3, review_status draft|reviewed|published, is_synthetic),
quiz_attempts (user, course, started_at, submitted_at, score, answers JSON).
Frozen contract:
- `GET  /api/v1/education/courses` student, doctor, super_admin
- `GET  /api/v1/education/courses/{id}/lectures` same
- `POST /api/v1/education/quizzes` student: `{course_id, count 1-20, difficulty?}` returns `{attempt_id, questions[{id, text, options[]}]}` (NEVER the answer). Only `published` questions.
- `POST /api/v1/education/quizzes/{attempt_id}/submit` the attempt owner, once: `{answers:[{question_id, option_index}]}` returns `{score, total, results[{question_id, correct, correct_index, explanation, source}]}`
- `GET  /api/v1/education/attempts` student: my history
- `POST /api/v1/education/questions` doctor, super_admin: creates `draft`
- `POST /api/v1/education/questions/{id}/review` super_admin: sets reviewed|published
Rules: score computed on the server; submitting twice = 409; a student cannot
read another student's attempt (404); every question shows `source` and, if not
published, is never served. Table-driven scoring tests with boundary values.
Seed: 2 courses, 6 lectures, 30 synthetic questions (mix of review_status).
Paste these: handoff/STATE.md, AGENTS.md, SCHEMA.md, backend/app/modules/pharmacy/*, backend/tests/test_pharmacy_matrix.py.

## B3 Dashboard counts + CSV drug import
- `GET /api/v1/dashboard` any logged-in role, role-specific counts only for the caller's own data:
  patient {upcoming_appointments, unpaid_invoices, active_consents, confirmed_lab_results};
  doctor {requested, upcoming_confirmed, unpaid_invoices_issued, patients_with_consent};
  pharmacist {drugs, unverified_drugs}; lab_staff {awaiting_confirmation};
  student {attempts, average_score}; super_admin {users_by_role, audit_rows_24h}.
- `POST /api/v1/admin/drugs/import` pharmacist, super_admin; multipart CSV, 2 MB / 1000 rows max,
  `dry_run=true` default, returns `{created, skipped, errors[{row, message}]}`; imported rows are always
  `unverified`; duplicates by (brand, strength) skipped; audited (counts only).

## B4 Real AI provider + feasibility
Add `gemini` and `groq` providers in `backend/app/ai/providers/` behind the existing gateway (timeout,
retry once, fallback to mock, kill switch `AI_KILL_SWITCH`). `AI_PROVIDER=mock` stays the default.
Golden set (40) and injection tests must still pass on the mock; add a `scripts/feasibility.py` that
calls each provider once and prints a table to paste into DECISIONS.md. Keys only from env.
Assistant answers from a real model still carry `unverified: true` unless every claim cites the corpus.

## B5 Clinic staff scoping
organizations, memberships(user, organization, role), clinic_admin manages staff of own organization only.
Doctors and invoices get an optional `organization_id`; clinic_admin can list own-clinic invoices and
doctors (never patient records). Matrix test: clinic A admin vs clinic B data = 404.

## B6 Care extras
chat_messages (appointment thread, only the two parties, rate limited, not logged in clear), chronic_readings
(glucose|bp|weight, patient own + consented doctor), medication_reminders + adherence_logs (patient own),
notifications (in-app only, no SMS/push provider).

## B7 Uploads, imaging metadata, branching case
files (private path, 5 MB, pdf/png/jpg only, owner + consent), lab file attach (no OCR engine: store only),
imaging_studies metadata, cases + case_nodes (branching clinical case, student). Text extraction/OCR and
pgvector retrieval only if B1-B6 and Nadeem's screens are merged.

## B8 Wrap
Break-it session (wrong ids, no login, bad input, role swaps), fix findings with a failing test first,
docs/REAL_DATA.md (remove synthetic data, production secrets, hosting, adding the real AI provider),
full regression green in CI, clean-clone run, tag `v0.1.0-demo`, freeze main.
