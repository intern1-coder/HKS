# Lessons-learned rules (mandatory for every contributor and every AI agent)

The file `docs/LESSONS_LEARNED.md` stores every error met in this project and how it was fixed.

## Before debugging any error
1. Search `docs/LESSONS_LEARNED.md` for the exact error text and for a keyword or tag
   (`grep -n -i "<text>" docs/LESSONS_LEARNED.md`).
2. If an entry matches, apply its fix first. If it works, add today's date to its "Seen again" line.
3. Only if nothing matches, or the known fix fails, start debugging.

## After fixing a new error
- Add an entry at the top of "Entries" using the format in that file: exact error text, where it
  happened, root cause, the exact fix, and how to prevent it (a test case ID where possible).
- If a known fix had to change, update that entry; never add a duplicate.
- A milestone is not done while a fixed error from it has no entry (checked in `PROGRESS.md` and
  the branch handoff checklist in `tests/AGENT_RUNBOOK.md` §9).

## Keep it useful
- One entry per distinct root cause. Exact messages, exact commands. No secrets, keys or real
  customer data in entries.
- Use the tags listed in the file so searches find related problems.
