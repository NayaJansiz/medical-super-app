# Schema (draft: names and relationships only)

Conventions: every table has id, created_at, updated_at; seeded rows have
is_synthetic = true.

## Core (Module 1)
- users (role, email, password_hash, full_name, is_active) [built Day 2]
- sessions (user_id, token_hash, expires_at, revoked_at) [built Day 2]
- organizations; memberships (user, organization, role)
- patient_profiles (user_id unique, allergies, surgeries, medical_history,
  medication_history) [built Day 3]. patient_id everywhere = patient_profiles.id
- files (owner, patient_id, type, size, private storage path)
- consents (patient_id, grantee_user_id, scope, expires_at, revoked_at)
  [built Day 3]. scope: records:read | records:write (write includes read);
  expires_at required, at most 365 days ahead
- audit_logs (actor_id, action, resource_type, resource_id, patient_id,
  at, outcome, detail) [built Day 3]. Append-only, no foreign keys, no
  updated_at. outcome: success | denied. detail: short text, never patient content

## Digital care (Module 2)
- doctor_profiles (user_id unique, specialty) [built Day 4]; availability_slots
  (doctor_id, starts_at, ends_at) [built Day 4]: one bookable window, UTC,
  15 to 120 minutes, in the future, at most 90 days ahead, no overlaps per doctor
- appointments (patient_id = patient_profiles.id, doctor_id = doctor_profiles.id,
  slot_id, status, jitsi_url) [built Day 4]
  status: requested -> confirmed -> completed | cancelled
  Double booking is stopped by a partial unique index on slot_id (any status
  except cancelled). jitsi_url is set on confirm and shown only to its two parties
- chat_messages (appointment or thread, sender, body)
- chronic_readings (patient, type [glucose|bp|weight], value, taken_at)
- notifications

## Clinic business (Module 3)
- clinics (organization); clinic_staff; services_rooms
- invoices (appointment, patient, amount, status); payments_ledger

## Pharmacy (Module 4)
- drugs (brand, active_ingredient [lower-case], strength, form, manufacturer,
  indications, contraindications, dose_guidance, source,
  verification_status verified|unverified) [built Dec 3]. Unique (brand, strength).
  dose_guidance is returned only when verification_status is verified
- interaction_rules (ingredient_a < ingredient_b, severity minor|moderate|severe,
  description, source, verification_status) [built Dec 3]. One row per pair,
  applied in both directions; "none" is never stored (no rule = none found)
- medication_reminders; adherence_logs

## Lab and radiology (Module 5)
- lab_tests (code, name, unit, source, verification_status) [built Dec 3]; reference_ranges (test, sex male|female|any, age band, low, high, critical_low, critical_high, source, verification_status) [built Dec 3]
- lab_results (patient_id = patient_profiles.id, test, value, sex, age_years, taken_at, flag, range snapshot, entered_by, confirmed, confirmed_by) [built Dec 3]. Flag computed on the server; patients and doctors see confirmed results only
- imaging_studies (patient, modality, file_id, metadata)

## AI (Module 6)
- documents; chunks (embedding vector); ai_requests (task, provider,
  tokens, latency, cache_key); golden_set_results

## Education (Module 7)
- courses (title unique, description) [built Dec 3]; lectures (course_id, position, title, content, source) [built Dec 3]
- tags (name unique); question_tags (question_id, tag_id) [built Dec 3]
- questions (course_id, text, options JSON, correct_index, explanation, source, difficulty 1-3, review_status [draft|reviewed|published]) [built Dec 3]
- quiz_attempts (user_id, course_id, question_ids JSON, started_at, submitted_at, score, answers JSON) [built Dec 3]
- cases; case_nodes (branching)
