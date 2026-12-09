# Learned lessons

Decisions and rules this project learned the hard way, kept short so a new session reads them in a
minute. This file is about **how we work and what we decided**. Errors with exact messages and their
fixes stay in `docs/LESSONS_LEARNED.md` (`L-nnn`).

## Status

- **VERIFIED**: the proof listed in the entry was checked (a command, a test or a commit) and still holds.
- **OPEN**: stated but not proven, or the meaning is not confirmed. Never treat an OPEN entry as settled.

## Entry format

```
### LL-<nnn> · <short title>
- Status: VERIFIED | OPEN · Date: YYYY-MM-DD · Source: <decision id, commit, conversation>
- Lesson: <one or two sentences>
- Proof: <exact command, test name or commit that shows it; for OPEN: what is missing>
- Applies to: <files, rules, milestones>
```

## Entries

### LL-003 · Merging needs the owner's explicit request
- Status: OPEN · Date: 2026-12-09 · Source: `.claude/rules/git-workflow.md`, owner instruction in the A1 session
- Lesson: An agent merges a pull request only when the owner asks for that merge in the same conversation.
  Opening a pull request and merging one are separate requests; asking for one is not asking for the other.
- Proof: the rule is written in `.claude/rules/git-workflow.md` and `CLAUDE.md`. The guard hook does **not** enforce
  it: `node .claude/hooks/guard-git.test.cjs` lists `gh pr merge 6 --squash` as allowed, so only the written rule
  stands in the way. Missing: a record of the incident that prompted this entry (none is in the repository), and
  the owner's decision whether a hook should ask before `gh pr merge`.
- Applies to: every agent session; `.claude/hooks/guard-git.cjs`.

### LL-002 · A guard-hook change counts only once it is on `main` and pulled
- Status: OPEN · Date: 2026-12-09 · Source: owner instruction after the guard blocked `gh pr create`
- Lesson: The guard hook (`.claude/hooks/guard-git.cjs`) is read from the checked-out working tree. Changing it on a
  feature branch does nothing for a terminal on another branch; the change takes effect in a clone after the
  merge to `main` and a `git pull`. After changing a rule that the hook enforces, check the version on `main` and
  run the hook's self-test.
- Proof (facts, checked 2026-12-09): `git show 91bcefd:.claude/hooks/guard-git.cjs | grep -c "return 'gh pr create'"`
  prints 1 (the old hook blocked it); the same on `main` prints 0; `git log --oneline -1 main --
  .claude/hooks/guard-git.cjs` shows `edd6737` (PR #9); `node .claude/hooks/guard-git.test.cjs` ends with
  "all passed". Missing: the owner confirmed this is the meaning of "guard hook not on main"; if it meant
  something else (for example that the hook is not applied to `main` at all), this entry is wrong.
- Applies to: `.claude/hooks/`, `.claude/settings.json`, `.claude/rules/git-workflow.md`.

### LL-001 · Millimetre sizes travel as decimal strings (D55)
- Status: VERIFIED · Date: 2026-12-09 · Source: decision D55 in `docs/00-decisions.md`
- Lesson: The sample catalog has 1.2 mm sheets and 19.05 mm pipes, so integer millimetres lose data. The API sends
  `size_mm` and `thickness_mm` as decimal strings with at most 2 decimals; quantities are decimal strings with at
  most 3. No float is ever sent. The database column type is chosen in A3 (for example `numeric(6,2)`).
- Proof (checked 2026-12-09): D55 is row 66 of `docs/00-decisions.md`; `backend/app/schemas/common.py` defines
  `Millimetres` with the pattern `^\d{1,5}(\.\d{1,2})?$` and `Quantity` with `^\d{1,9}(\.\d{1,3})?$`; that
  pattern appears 10 times in `docs/openapi.json`; `uv run pytest ../tests/unit -k "a0_15 or sample_catalog or
  a0_03"` gave 46 passed (the A0-15 quantity and size cases, `test_sample_catalog.py`).
- Applies to: `docs/API.md`, `docs/DATABASE.md` (A3 settles the column), `frontend/shared` client.
