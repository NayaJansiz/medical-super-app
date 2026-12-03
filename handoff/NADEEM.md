# Nadeem: frontend chunks (backend is Naya's; assume every endpoint below exists)

Setup: `make setup`, `make dev` (API 8000, Vite 5000). Before a backend PR merges, work with
`VITE_USE_MOCK=true` (mock layer in `frontend/src/api/client.ts`). One small PR per chunk, self-merge on
green CI. Push drafts early.

## Rules for all screens
- Every string in `en.json` and `ar.json`; Arabic is RTL; test both.
- Route guards (`RequireAuth`, role guards like `PatientOnly`) are convenience only; the server enforces.
- Use the error shape `{error:{code,message,details}}`; show `message`, handle 401 (go to login), 403/404, 409, 429.
- Anything with `unverified: true` or `verification_status: "unverified"` shows the shared
  `<UnverifiedBadge />` (build it in N0) and the `notice` text. Never hide it, never style it as "ok".
- Synthetic data: show a small "demo data" footer note on medical screens.
- Never show a dose unless the API returned `dose_guidance`; show `dose_guidance_note` otherwise.

## Order (the order is also the cut line if time runs out)
| ID | Chunk | Endpoints | Role |
|----|-------|-----------|------|
| N0 | `UnverifiedBadge`, nav shell with role-based menu, `DemoNote` | `/me` | all |
| N1 | My access log | `GET /audit-logs/me?others_only=true` | patient |
| N2 | Booking: find doctor, pick slot, request, my appointments, cancel | `/doctors`, `/doctors/{id}/slots`, `/appointments*` | patient |
| N3 | Doctor: profile, add/delete slots, confirm, cancel, complete, video link | `/doctors/me/*`, `/appointments*`, `/consents/received` | doctor |
| N4 | Invoices: create after completed, list, pay, payments ledger | `/invoices*`, `/payments` | doctor, patient |
| N5 | Assistant chat: question box, answer, citations, emergency banner (red, first), unverified badge | `POST /assistant/chat` | all |
| N6 | Pharmacy: search, drug page, alternatives, interaction checker (2-10 drugs) | `/drugs*`, `/interactions/check` | patient, doctor, pharmacist |
| N7 | Lab: patient results table with flags; lab_staff entry and confirm; doctor view with consent | `/lab/*`, `/patients/*/lab-results` | patient, doctor, lab_staff |
| N8 | Education: courses, lectures, quiz run, result review, history; question draft + review | `/education/*` | student, doctor, super_admin |
| N9 | Role-based dashboard on the home page | `GET /dashboard` | all |
| N10 | Pharmacist CSV import (dry run first), admin audit log table | `/admin/drugs/import`, `/audit-logs` | pharmacist, super_admin |
| N11 | Playwright: login in Arabic, book an appointment (then pharmacy check, quiz) | - | - |
| N12 | Demo script, user guide per role, known-limitations list | - | - |

## Per-chunk template (PR description)
Goal · Acceptance (both languages, error states, role guard) · Out of scope · How to test (account, steps).

## Contracts
Existing: read the router docstrings, or `/openapi.json` from the running API. Lab (B1) is in
NAYA.md. Education (B2), dashboard and CSV import (B3) are frozen there; if you need a field
changed, open a draft PR with the type change in `frontend/src/api/types.ts` and tag Naya.

## Handoff for Nadeem's own Claude chats
Use the START PROMPT in handoff/README.md but name your chunk (e.g. "N5") instead of the STATE.md
"Next chunk". Update the N row in STATE.md in the same PR.
