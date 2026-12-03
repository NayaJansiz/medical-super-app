# Current phase

The plan lives in PLAN.md. This file holds only today's task cards.

## Thu 3 Dec: final day

### Naya
1. Merge in this order, each PR approved by Nadeem: workflow upgrade, billing,
   assistant endpoint.
2. Hardening-lite: security headers, CORS, login rate limiting, audit_logs
   append-only trigger (migration).
3. Feasibility test (VPN off) and the DECISIONS.md table.
4. Break-it session with Nadeem, the "fill with real data" guide, tag
   `v0.1.0-demo`, freeze `main`.

### Nadeem
1. Screens in order: my access log, booking and doctor, invoices, assistant
   chat. One small PR each, merged on green CI.
2. Review Naya's PRs when tagged (upgrade, billing, assistant endpoint,
   hardening, and #18 after the fact).
3. One Playwright flow, demo script, user guide per role, known limitations.

### Rules for today
- Nothing is cut and there is no midday freeze (Naya, Thu 3 Dec). Work the chunks in handoff/.
- Never cut: authorization matrix tests, audit log, consent, emergency
  escalation tests, the "unverified" label, synthetic-data flags.

### Handoffs
Start every Claude chat with the START PROMPT in handoff/README.md. The baton is handoff/STATE.md.
