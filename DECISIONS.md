# Decisions log

| Date | Decision | Why | Who |
|------|----------|-----|-----|
| 2026-11-22 | Trunk-based Git, no develop branch | 2 people, 10 days | both |
| 2026-11-22 | Python/FastAPI backend, React/TypeScript frontend | AI, RAG, OCR and CSV import are the hardest modules and Python's ecosystem is strongest there. Pydantic gives built-in validation. Cost: two languages. | both |
| 2026-11-22 | AGENTS.md in repo is the source of truth for AI instructions | Free Claude Projects are not shared; ChatGPT, Gemini and Replit cannot see them | both |
| 2026-11-22 | uv with lock file | Identical environments on both machines | both |
| 2026-11-25 | Denied access to a patient record returns 404 and is audited as outcome=denied | Does not reveal that a record exists (CONVENTIONS) and leaves a trail of probing | A |
| 2026-11-25 | Consent scopes: records:read and records:write (write includes read); expiry required, max 365 days | Simplest rule that still limits what a doctor can do; per-section scopes later | A |
| 2026-11-25 | Doctors find patient ids through GET /consents/received, not by guessing | Avoids ID enumeration; patient_id = patient_profiles.id | A |
| 2026-11-25 | No break-glass (emergency) access in the 10-day build | Needs its own review and rules; on the post-demo list | A |
| 2026-11-25 | audit_logs is append-only, has no foreign keys and no updated_at; reads and denials are committed to the log before data is returned | The log must survive and must not be editable; no access without a log row | A |
| 2026-11-28 | Doctors create each slot explicitly (15 to 120 min, no overlaps); no weekly schedule | Simplest model that supports no-double-booking; schedules can generate slots later | A |
| 2026-11-28 | A doctor is bookable only while their user is currently an active doctor | Same lesson as the consent role check: roles change, so check at access time | A |
| 2026-11-28 | Booking requires a patient profile (409 PROFILE_REQUIRED); appointment.patient_id = patient_profiles.id | Keeps ids and the patient's access log consistent with consents | A |
| 2026-11-28 | An appointment does not give the doctor access to the patient's record; consent stays separate | Least privilege; the patient grants record access on purpose | A |
| 2026-11-28 | Double booking is prevented by a database partial unique index, not only by app checks | Two simultaneous requests cannot both succeed; tested with threads and on Postgres | A |
| 2026-11-28 | Patient or doctor may cancel until the slot starts; the doctor may confirm only before it starts and complete any time after confirming | Simple rules that keep the demo easy | A |
| 2026-11-28 | Video link is JITSI_BASE_URL plus a random room name, created on confirm and shown only to the patient and the doctor | Unguessable; never derived from ids | A |
| 2026-12-03 | Pharmacy is read-only for patient, doctor, pharmacist and super_admin; every seeded drug and rule is unverified and synthetic | Safe default; verification needs a real reviewer and sources | A |
| 2026-12-03 | A dose is never returned unless the drug is verified; every answer carries verification_status and a notice | SAFETY_RULES.md and AGENTS.md rule 8 | A |
| 2026-12-03 | "No interaction found" is reported as severity none with an unverified label and "not proof of safety" | Absence of a rule is not evidence | A |
| 2026-12-03 | Drug and interaction lookups are not audited | Reference data, no patient data involved | A |

## Feasibility table (fill on Day 1)
| Service | Works for us? | Works from Syria? | Free limits | Fallback | Date checked |
|---------|---------------|-------------------|-------------|----------|--------------|
| Replit | | | | | |
| Gemini (AI Studio) | | | | | |
| Groq | | | | | |
| OpenRouter | | | | | |
| Hugging Face | | | | | |
| Embedding source | | | | | |
| Neon / Supabase | | | | | |
| GitHub Actions | | | | | |

## Replit credit log
| Date | Balance | Note |
|------|---------|------|
