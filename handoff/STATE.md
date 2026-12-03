# STATE (the baton). Update at the end of every chunk.

Last updated: Thu 3 Dec 2026 · Baseline on main (`69ce84a`): 619 backend tests pass. With B1 (merged): 713 pass. With B2: 801 pass, 1 skipped. Migration head: 0010.

Scope decision (Thu 3 Dec, Naya): NOTHING is cut. Pharmacy, lab, education
and quiz, dashboard, CSV import all ship today. No midday freeze.

## Chunk board
| ID | Owner | Chunk | Status |
|----|-------|-------|--------|
| P0 | Naya | Apply workflow upgrade, merge #19..#25 backlog, fill feasibility table | todo (Naya by hand) |
| B1 | Naya/Claude | Lab backend: tests, reference ranges, results, flags | DONE, merged |
| B2 | Naya/Claude | Education + quiz backend | DONE (801 tests pass), merge it |
| B3 | Naya/Claude | Dashboard counts + CSV drug import | todo |
| B4 | Naya/Claude | Real AI provider behind the gateway + feasibility script | todo |
| B5 | Naya/Claude | Clinic staff scoping (organizations, memberships) | todo |
| B6 | Naya/Claude | Care extras: chat, reminders, chronic readings, notifications | todo |
| B7 | Naya/Claude | Lab file upload, image archive metadata, branching case | todo |
| B8 | Naya/Claude | Break-it session fixes, regression, REAL_DATA.md, tag v0.1.0-demo | todo |
| N1..N12 | Nadeem | Frontend screens (see NADEEM.md) | todo |

## Next chunk
B3 (Dashboard counts + CSV drug import). Card: handoff/NAYA.md. Merge B2 first; B3 starts from main after that.

## Contracts frozen for the frontend
Lab: built (B1). Education: built (B2); served questions also carry `source` and
`is_synthetic`, and responses carry `notice` (additions only). Dashboard, CSV import: frozen in NAYA.md, safe to
build against with `VITE_USE_MOCK=true` before the backend merges.

## Blockers / notes
- No endpoint lists draft questions: review needs the id returned at creation.
  Nadeem's review screen (N8) needs a list endpoint; add it if agreed.
- AI provider access from Syria untested. Mock stays default until B4 passes.
- Nothing on this board is marked done until it is merged to main.
