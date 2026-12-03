# STATE (the baton). Update at the end of every chunk.

Last updated: Thu 3 Dec 2026 · Baseline on main (`69ce84a`): 619 backend tests pass. With B1 (bundle 2): 713 pass, 1 skipped. Migration head: 0009.

Scope decision (Thu 3 Dec, Naya): NOTHING is cut. Pharmacy, lab, education
and quiz, dashboard, CSV import all ship today. No midday freeze.

## Chunk board
| ID | Owner | Chunk | Status |
|----|-------|-------|--------|
| P0 | Naya | Apply workflow upgrade, merge #19..#25 backlog, fill feasibility table | todo (Naya by hand) |
| B1 | Naya/Claude | Lab backend: tests, reference ranges, results, flags | DONE in bundle 2 (713 tests pass), merge it |
| B2 | Naya/Claude | Education + quiz backend | todo |
| B3 | Naya/Claude | Dashboard counts + CSV drug import | todo |
| B4 | Naya/Claude | Real AI provider behind the gateway + feasibility script | todo |
| B5 | Naya/Claude | Clinic staff scoping (organizations, memberships) | todo |
| B6 | Naya/Claude | Care extras: chat, reminders, chronic readings, notifications | todo |
| B7 | Naya/Claude | Lab file upload, image archive metadata, branching case | todo |
| B8 | Naya/Claude | Break-it session fixes, regression, REAL_DATA.md, tag v0.1.0-demo | todo |
| N1..N12 | Nadeem | Frontend screens (see NADEEM.md) | todo |

## Next chunk
B2 (Education + quiz backend). Card: handoff/NAYA.md. Merge bundle 2 (B1) first; B2 starts from main after that.

## Contracts frozen for the frontend
Lab: built (B1). Education, dashboard, CSV import: frozen in NAYA.md, safe to
build against with `VITE_USE_MOCK=true` before the backend merges.

## Blockers / notes
- AI provider access from Syria untested. Mock stays default until B4 passes.
- Nothing on this board is marked done until it is merged to main.
