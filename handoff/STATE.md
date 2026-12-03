# STATE (the baton). Update at the end of every chunk.

Last updated: Thu 3 Dec 2026 · Baseline on main (`69ce84a`): 619 backend tests pass. With B1 (merged): 713 pass. With B2 (merged): 801 pass, 1 skipped. With B3: 833 pass, 1 skipped. With B4: 868 pass, 1 skipped. Migration head: 0010.

Scope decision (Thu 3 Dec, Naya): NOTHING is cut. Pharmacy, lab, education
and quiz, dashboard, CSV import all ship today. No midday freeze.

## Chunk board
| ID | Owner | Chunk | Status |
|----|-------|-------|--------|
| P0 | Naya | Apply workflow upgrade, merge #19..#25 backlog, fill feasibility table | todo (Naya by hand) |
| B1 | Naya/Claude | Lab backend: tests, reference ranges, results, flags | DONE, merged |
| B2 | Naya/Claude | Education + quiz backend | DONE, merged |
| B3 | Naya/Claude | Dashboard counts + CSV drug import | DONE, merged |
| B4 | Naya/Claude | Real AI provider behind the gateway + feasibility script | DONE (868 tests pass), merge it |
| B5 | Naya/Claude | Clinic staff scoping (organizations, memberships) | todo |
| B6 | Naya/Claude | Care extras: chat, reminders, chronic readings, notifications | todo |
| B7 | Naya/Claude | Lab file upload, image archive metadata, branching case | todo |
| B8 | Naya/Claude | Break-it session fixes, regression, REAL_DATA.md, tag v0.1.0-demo | todo |
| N1..N12 | Nadeem | Frontend screens (see NADEEM.md) | todo |

## Next chunk
B5 (Clinic staff scoping). Card: handoff/NAYA.md. Merge B4 first; B5 starts from main after that.

## Contracts frozen for the frontend
Lab: built (B1). Education: built (B2); served questions also carry `source` and
`is_synthetic`, and responses carry `notice` (additions only). Dashboard, CSV import: built (B3), fields as in NAYA.md.
- Dashboard is a flat object; `average_score` is a percentage 0-100 or null;
  `clinic_admin` gets `{}` until B5.
- Import: multipart field `file`; `dry_run` is a QUERY parameter (`?dry_run=false`
  to save). CSV columns: brand, active_ingredient, strength, form, source
  (required); manufacturer, indications, contraindications, dose_guidance
  (optional). Row numbers count the header as row 1.

## Blockers / notes
- No endpoint lists draft questions: review needs the id returned at creation.
  Nadeem's review screen (N8) needs a list endpoint; add it if agreed.
- AI provider access from Syria untested. Mock stays default until
  `uv run python scripts/feasibility.py` passes (Naya runs it, VPN off).
- Real providers were tested with fake responses only, never against the live APIs.
- New dependency `python-multipart` (run `uv sync`).
- The 2 MB limit is checked after the upload is received; cap the request body
  size at the host or in B8.
- Nothing on this board is marked done until it is merged to main.
