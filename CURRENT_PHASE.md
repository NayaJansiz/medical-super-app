# Current phase

The plan lives in PLAN.md. This file holds only today's task cards.

## Sun 29 Nov

### Naya
1. Apply the workflow upgrade: `python3 scripts/apply_upgrade.py`, commit, PR, merge.
2. Invoices and payments ledger (thin).
   - Goal: when an appointment is completed, the doctor can issue an invoice;
     the patient sees it; the doctor marks it paid (cash).
   - Acceptance criteria: invoice only for a completed appointment of that
     doctor; one invoice per appointment; status issued, paid; amount is a
     positive whole number with a currency code; patient sees only their own
     invoices; every write audited; authorization matrix for all roles.
   - Out of scope: card payments, clinic scoping, refunds.

### Nadeem
- Patient screens: profile (view, edit), consents (grant by doctor email with
  scope and expiry, list, revoke), my access log. English and Arabic (RTL),
  360px width, clear error messages. API: `/api/v1/patients/me/profile`,
  `/api/v1/consents`, `/api/v1/audit-logs/me` (see `/docs` on the running API).
- Open a draft PR today, even if unfinished.

### Both
- AI provider feasibility test (VPN off first). Fill the table in DECISIONS.md.
