# Handoff system (read first)

GitHub is the shared memory. Claude accounts do not share chats or memory, so
every chunk ends by writing `handoff/STATE.md` and every new chat starts by
reading it.

Files: `MASTER_PLAN.md` (schedule, rules, gates) · `STATE.md` (baton) · old plans
are in `docs/archive/`.

## Rules for every chunk
1. One chunk = one chat = one PR (about 400 changed lines max).
2. Low token mode: no re-explaining files, no option lists, answers under 10
   lines, code in full only for changed files.
3. Stop at the end of the chunk. Do not start the next one in the same chat.
4. Switch to the next account when a chunk is done, or at about 70% of the
   usage limit (finish the current file, write STATE.md, stop).
5. Safety list never moves: authorization matrix tests, audit log, consent,
   emergency escalation tests, the "unverified" label, `is_synthetic`.

## Changing the plan
Naya and Nadeem can both change `MASTER_PLAN.md`, through a small PR of its own.
1. Start from the latest `main`. Edit only the lines that change; do not rewrite
   the file.
2. Keep the batch ids (`F5`, `R1b`) and the `- [ ] **ID Title** (lane, size)`
   format in section 7: CI reads it. Never tick a box in a planning PR.
3. Add a row to `DECISIONS.md` with the reason and who decided.

Prompt for a fresh Claude chat:
```
Repo: github.com/NayaJansiz/medical-super-app. Read handoff/README.md,
handoff/STATE.md and handoff/MASTER_PLAN.md. I want to change the plan:
<what you want>. Show me the changed lines first. Then open one PR with only
that change and a row in DECISIONS.md. Do not build anything.
```

## START PROMPT (paste into a fresh Claude chat)
```
Repo: github.com/NayaJansiz/medical-super-app (clone it if you can run code).
Read in this order: handoff/STATE.md, AGENTS.md, CONVENTIONS.md, SAFETY_RULES.md,
handoff/MASTER_PLAN.md sections 0, 1 and 4, then the batch card named in
STATE.md "Next batch". Do ONLY that batch. Low token mode.
Real services are required: do not leave a mock where the card says live.
Run `make check` before you finish. At about 70% of usage, finish the current
file, update STATE.md "Resume at", and stop.
```
If the chat cannot clone, paste the files listed in the chunk card's
"Paste these" line instead.

## END CHECKLIST (the last thing in every chunk)
- [ ] `make check` green (state the test count)
- [ ] MASTER_PLAN.md box ticked as exactly `[x]`
- [ ] `handoff/STATE.md` updated: chunk status, test count, next chunk, blockers
- [ ] DECISIONS.md and SCHEMA.md updated if the chunk changed them
- [ ] Output: changed files in full, same paths as the repo, plus one commit
      message line (`feat: ...`). Upload them to GitHub as one PR.
