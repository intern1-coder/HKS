# Test cases: Phase 0 (foundations)

Format and rules: `tests/README.md`. All start as `Not run`.

| ID | FR | Type | Steps | Expected | Result | Evidence |
|---|---|---|---|---|---|---|
| P0-01 | — | manual | Fresh clone; `pnpm install --frozen-lockfile` | installs with no errors | Not run | |
| P0-02 | — | manual | `pnpm lint && pnpm typecheck` | both exit 0 | Not run | |
| P0-03 | — | unit | `pnpm test` with one sample test in `packages/core` | 1 passed | Not run | |
| P0-04 | — | manual | `pnpm db:start && pnpm db:reset` | local Supabase up, empty schema applied | Not run | |
| P0-05 | — | e2e | `pnpm test:e2e` with one smoke test per app | both apps load, title correct | Not run | |
| P0-06 | — | manual | Open a PR | CI runs lint, typecheck, unit, e2e; all green | Not run | |
| P0-07 | — | manual | Open the PR's preview URLs | staff app and website load over HTTPS | Not run | |
| P0-08 | NFR-05 | manual | `git grep` for keys; check `.env.example` | no secret values committed; names only | Not run | |
| P0-09 | — | manual | Commands section in `CLAUDE.md` | matches real scripts in `package.json` | Not run | |
