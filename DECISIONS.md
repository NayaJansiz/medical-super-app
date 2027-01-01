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
| 2026-12-03 | Lab flags are computed on the server from the range matching sex and age; the client cannot send a flag | Single source of truth, testable with boundary values | A |
| 2026-12-03 | Lab staff supply sex and age with each result (stored on the result); patient_profiles is not changed | Avoids a migration on an existing table; labs record this on the request anyway | A |
| 2026-12-03 | Lab staff find a patient by email; unknown email, non-patient and no profile all return the same 404, audited as denied | No ID enumeration, no leak of who exists | A |
| 2026-12-03 | Results are saved unconfirmed; patients and doctors see confirmed ones only; any lab_staff or super_admin may confirm (no second-person rule in the demo) | Keeps the demo to one lab account; a four-eyes rule is on the post-demo list | A |
| 2026-12-03 | A lab result stays "unverified" until confirmed and while its reference range is unverified; the range used is stored on the result | Seeded ranges are invented; later range edits must not rewrite history | A |
| 2026-12-03 | Scope decision: nothing is cut for the demo; work is split into chunks with handoffs (handoff/) | Naya's call on Thu 3 Dec | Naya |
| 2026-12-03 | Only published questions are served; answers and explanations are returned only after submission; the score is computed on the server | A student must not be able to read or forge the result | A |
| 2026-12-03 | A quiz serves up to `count` questions (fewer if the bank is smaller, 409 if none); unanswered counts as wrong; one submission per attempt, enforced by a conditional update | Simple, and two simultaneous submissions cannot both succeed | A |
| 2026-12-03 | Served questions also return `source` and `is_synthetic` (added to the frozen contract) | The B2 card requires every question to show its source | A |
| 2026-12-03 | Seeded courses and questions are about invented things only; super_admin may publish any question, including their own | No invented text can be mistaken for medical teaching; demo has no second reviewer | A |
| 2026-12-03 | Dashboard returns counts only and is not audited; lab_staff counts their own entries; average_score is the mean percentage of submitted attempts | No record content leaves; raw scores of different quiz lengths cannot be averaged | A |
| 2026-12-03 | CSV import: bad file rejected whole, bad rows reported and good rows saved; unknown columns rejected; duplicates matched ignoring case; imported rows are unverified and is_synthetic | A file can never mark itself verified; the project holds synthetic data only | A |
| 2026-12-03 | gemini and groq use the standard library over HTTPS; models set by GEMINI_MODEL / GROQ_MODEL; redirects refused | No new dependency; model names get retired; a redirect would forward the key | A |
| 2026-12-03 | A real provider is retried once on timeout, network error, 429 or 5xx, then the mock answers; other failures and a missing key go to the mock at once | The demo keeps working; the log records every fallback | A |
| 2026-12-03 | A real model's answer is unverified unless every sentence cites a verified reference | Strict is the safe failure | A |
| 2026-12-03 | With a real provider the typed question leaves the server; demo users type synthetic questions only | Third-party service, synthetic data only | A |
| 2026-12-15 | The Thu 3 Dec cut list is superseded: nothing is cut; the schedule is `handoff/MASTER_PLAN.md` (batches, lanes, gates) | Replit deadline is gone; the target is a production-grade build, not a one-day demo | Naya |
| 2026-12-15 | Real services policy: every external dependency is wired to a real provider and verified live at least once; mocks stay only as test doubles and as a fallback behind a switch | A mock that passes proves nothing about the live path | Naya |
| 2026-12-15 | Real services is not real patient data: the database holds `is_synthetic=True` data only until Gate G3 is signed off | Provider terms, legal basis and clinical review come first | Naya |
| 2026-12-15 | Hosting target: Render (app) + Neon (Postgres), pooled connection, secrets in Render env, GitHub secrets and local `.env` only | Public repo, so no secret ever lives in it | Naya |
| 2026-12-15 | Open decisions D1..D8 (Render plan, AI providers, email, data region and legal basis, payments, SMS, clinical reviewer, domain) are tracked in STATE.md with the defaults from MASTER_PLAN.md section 6 | Defaults let work continue while owners decide | Naya |
| 2026-12-16 | AI provider order: the strongest model is primary (gpt-oss-120b on Groq); on failure the gateway falls to Gemini, then NVIDIA NIM, then OpenRouter `:free` models, then the mock (behind the kill switch). The order is re-checked after the R3 evaluation | Published roundups rank gpt-oss-120b top among open models on health tasks (self-reported, not independent); free tiers have low caps, so one provider is not enough | Naya |
| 2026-12-16 | The ordered failover chain replaces the 2026-12-03 rule "one real provider, retried once, then the mock"; the mock stays the last step | One provider hitting its free cap should not drop straight to the mock | Naya |
| 2026-12-16 | A generic `openai_compat` provider (AI_BASE_URL, AI_MODEL, optional key) is added in R1; it goes through the same PII filter, output filter and kill switch as the others | Lets NVIDIA NIM, a hosted MedGemma or any OpenAI-compatible endpoint be added by configuration | Naya |
| 2026-12-16 | Free AI tiers receive synthetic data only; Gemini's free tier may use prompts to improve Google products | Privacy terms differ by provider and are unverified for Groq; real data is also blocked by Gate G3 | Naya |
| 2026-12-16 | MedGemma 2 is not used in the live app: no Hugging Face Inference Provider serves it and the official hosted route (Vertex AI) is paid. It may be run locally or on a temporary notebook for the R3 comparison only | A free live path does not exist; the model card says outputs need validation and are not for direct clinical use | Naya |
| 2026-12-25 | Schedule is MASTER_PLAN.md version 2: three releases, live fixes first | Review of 25 Dec; nothing is cut | Naya |
| 2026-12-25 | Hosted registration is by one shared invite code; accounts made while it is not open are is_synthetic | Anyone could register on the live site, which broke the synthetic-only rule | Naya |
| 2026-12-25 | Hosted environments never answer from the mock provider (replaces the last step of the 2026-12-03 and 2026-12-16 fallback rules) | A canned text shown as a health answer is worse than "not available" | Naya |
| 2026-12-25 | Failed logins are also counted per email (20 in 15 minutes), whatever the address | The address may be forged. Cost: someone can deliberately block one account for up to 15 minutes; E2 revisits this | Claude, for Naya to confirm |
| 2026-12-25 | The assistant is not switched on for users until a second, model-based emergency check runs behind the keywords (R1b) | Keywords missed 20 and 21 of 30 newly written phrases in two rounds | Claude, for Naya to confirm |
| 2026-12-25 | Emergency detection must understand any dialect, so the model-based check (R1b) judges meaning; keywords are only the first net | Real wording cannot be listed in advance | Naya |
| 2026-12-26 | One main provider and one fallback, both set by address, model and key; the separate Groq and Gemini code is removed. Replaces the four-step order of 2026-12-16 | MASTER_PLAN version 2 (R1a). Both services can still be used through the same settings | Claude, for Naya to confirm |
| 2026-12-26 | Sign-up on the live demo is open to anyone for now, without a code; accounts stay marked synthetic. Replaces the invite code of 2026-12-25 | Easier testing while there is no real patient data | Naya |
| 2026-12-26 | People can choose "doctor" when they sign up to the demo. The server refuses it once hosted accounts are real (Gate G3) | Testing both sides without editing the database; a doctor still sees a record only with the patient's consent | Naya |
| 2026-12-28 | If the second emergency check gives no clear verdict, the question is not answered. Each question costs two model calls, so the daily default drops from 80 to 40 questions | Not answering is safer than answering an unseen emergency | Claude, for Naya to confirm |
| 2026-12-28 | The assistant uses Gemma 4 26B on Cloudflare Workers AI (DEC2). It passed the dialect test. Its reasoning is off (`AI_THINKING`), and the backup is a second try of the same model | Naya asked for any model that is fast, accurate and free. Free every day (10,000 units), prompts are not kept or used for training, and no ban on health information was found in the terms | Naya asked, Claude chose |
| 2026-12-28 | v0.2 starts with the health card, sharing it by QR code and offline use, then readings and photos of old papers. Lab, education and dashboards follow | Booking and family files already exist in Syria; the app pages read on 28 Dec do not mention these three. Not checked by using the apps | Naya |
| 2026-12-28 | A health card code works for 1 hour, 24 hours (default) or 7 days, at most 5 at a time, and can be opened 60 times an hour. The link carries the code after "#". Openings are logged under the code's own number, because the reader has no account | The code never reaches a server log, and one code cannot flood the access log | Claude, for Naya and Nadeem to confirm |
| 2026-12-28 | For use without internet, the phone keeps one unencrypted copy of the health card and coming visits, without video links. It is erased at log out, when the server says the session ended, when someone else signs in, or when the app is opened after 30 days | An emergency does not wait for a connection. Cost: anyone who can open the phone can read the card until then | Claude, for Naya to confirm |
| 2026-12-28 | Readings need attention by fixed limits only: blood pressure above 180 or 120, sugar below 70 or above 250 mg/dL, more than 2 kg gained in 3 days. The doctor's list covers 14 days, and a doctor sees readings through the consent that already covers the record. Sources are in `readings/flags.py` | Published limits (AHA/ACC, ADA, ESC), no model. A clinician must confirm the limits and the advice before Gate G3 | Claude, for Naya, Nadeem and a clinician to confirm |
| 2027-01-01 | The assistant answers from 1,017 MedlinePlus health topic summaries (public domain; their encyclopedia and drug pages are not, and are never imported). No clinician has reviewed them for this app, so every answer stays "not reviewed". The app shows the source with a link, in Arabic when MedlinePlus has an Arabic page. WHO texts were left out: I have not confirmed their licence | A clear licence and a trusted author. Cost: the texts are English, so the model translates | Claude, for Naya, Nadeem and a clinician to confirm |
| 2027-01-01 | Search: the model first names the topic in English, then a plain word search finds the page. No pgvector and no embedding provider. Measured on 120 labelled questions: right page in the first 4 for 40/40 English, 40/40 Arabic and 37/40 Syrian. Searching the same texts with multilingual vectors (bge-m3) alone found far fewer Arabic pages, and adding vectors after the naming step was no better (40, 40, 38) | One more short model call (about half a second), nothing new to run or pay for | Claude, for Naya and Nadeem to confirm |
| 2027-01-01 | When a safety check refuses a real model's answer, the model gets one more try with the reason. The same checks run on the second answer, and a second refusal hides it | Fewer "I can't answer" replies without loosening any check | Claude, for Nadeem to confirm |
| 2027-01-01 | The assistant remembers the conversation: the browser sends the last turns with each question, and the server uses 4 of them and stores none. They are treated as data that anyone could have written, lose personal details, and go through the emergency check too | "And for children?" and "it got worse" mean something. Cost: a little more of the daily quota for each question | Claude, for Naya and Nadeem to confirm |
| 2027-01-01 | The assistant may ask one short question back instead of answering, at most two in a row. The question goes through the dose, diagnosis and harmful advice checks, must be short and end with a question mark, and the line about emergencies stays under it | A vague complaint gets a better answer than a general text | Claude, for Naya, Nadeem and a clinician to confirm |
| 2027-01-01 | Each patient can let the assistant use their own record. Off at first. When on, allergies, medicines, conditions, surgeries and the last 3 readings of each kind go to the provider with a question that is answered, without the name, phone numbers or dates. The emergency check and the search do not get it. Turning it on or off and every use are in the audit log. Synthetic data only: real data also needs Cloudflare's written consent (G3) | The answers can warn about an allergy or a medicine. The person decides | Naya, 1 Jan. Nadeem to review |
| 2027-01-01 | The assistant prepares steps (save a reading, find a free visit, open a page) and never carries one out: the patient's tap calls the same API as the app's own pages. Numbers must stand in what the person wrote, commands off the list are refused, and a pressure said as 13 over 8 is shown as 130/80. | A model can misread a number or be tricked by text. A tap on the exact numbers keeps the person in charge | Claude, within step 3 of the plan shown to Naya. Nadeem to review |
| 2027-01-01 | R7 does not wait for B7a: the photo of a lab report is read and then forgotten, neither it nor the results are stored. The name on the paper cannot be removed by the server, so the person covers the top of the picture first, and only the covered picture leaves the phone. The dose filter lets lab units per dl or per l through. | Nothing to store means no quota, no access rules and less to lose. Saving reports can come with B7a | Claude, step 4 of the plan shown to Naya. Nadeem to review |
| 2027-01-01 | Nadeem owns F6 and F7 from start to end. | Work that does not touch the assistant | Naya |

## Feasibility table (fill on Day 1)
| Service | Works for us? | Works from Syria? | Free limits | Fallback | Date checked |
|---------|---------------|-------------------|-------------|----------|--------------|
| Replit | n/a: development left Replit (see 2026-11-27) | | | | |
| Gemini (AI Studio) | yes (gemini-3.5-flash-lite, 2026-12-16) | FILL: yes if run with VPN off | FILL: copy from AI Studio rate-limit page | Groq, NVIDIA NIM, OpenRouter, mock | 2026-12-16 |
| Groq | yes (openai/gpt-oss-20b default; gpt-oss-120b: FILL after rerun with GROQ_MODEL set) | FILL: yes if run with VPN off | FILL: copy from Groq console limits page for the model | Gemini, NVIDIA NIM, OpenRouter, mock | 2026-12-16 |
| OpenRouter | | | | | |
| Hugging Face | | | | | |
| Embedding source | | | | | |
| Neon / Supabase | | | | | |
| GitHub Actions | | | | | |

## Replit credit log
| Date | Balance | Note |
|------|---------|------|

## 2026-11-27 decisions (partly superseded 2026-12-15: the cut list and 6-day finish no longer apply; see MASTER_PLAN.md)
- **6-day finish.** Replit Core ends 3 Dec, so the remaining modules are
  compressed into 6 days (see PLAN.md). Cut list agreed: radiology, OCR, SMS,
  doctor-patient chat, chronic charts, reminders, model-based triage.
- **Leave Replit.** Development moves to GitHub Codespaces or local; Replit is
  optional. Reason: Replit's free plan has limited compute and no Full build.
  See docs/DEV_ENVIRONMENT.md.
- **Risk-based review.** The other engineer approves auth, consent, audit, AI
  safety, security code, migrations and CI changes. Everything else
  self-merges on green CI. CODEOWNERS requests reviews automatically.
- **Migrations tested on Postgres in CI** (new `migrations` job), because unit
  tests use SQLite.
- **Repo is public.** Synthetic data only, no secrets, ever.
