# #4 + #29: open-in-view off, explicit HikariCP config per service

| | |
|---|---|
| Reference | secure-shop findings #4 + #29 (moved ahead of #30 by Fahim, 2026-11-14) |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #4, #29 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Depends on | — |
| Related | Blocks `tx-00-adr-no-transactional` (ADR-0015 cites this config as its precondition and check); #2, #30, T18 |
| Stage | done |
| Created | 2026-11-14 |

## Task

**#4:** `spring.jpa.open-in-view` is not set in order-, product- or user-service, so it defaults to `true`. The Hibernate session, and the JDBC connection it took, stay open for the whole web request, including JSON serialisation and anything that runs after the first query. Fix: `spring.jpa.open-in-view=false` in all three services.

**#29:** no `spring.datasource.hikari.*` property anywhere, so all three run Hikari's defaults:
- pool size 10, and `minimum-idle` equal to it
- 30 s `connection-timeout`
- no leak detection
- the same pool name, `HikariPool-1`, in every service

Fix:
- per-service `pool-name`
- small explicit `maximum-pool-size` (5) and `minimum-idle` (2)
- `connection-timeout=3000`
- `leak-detection-threshold=2000`
- map a pool timeout to `503` instead of `500`
- record the values in `docs/development.md`

**Why first (Fahim, 2026-11-14):** removing `@Transactional` gives no real benefit while OSIV keeps the connection for the whole request anyway. The leak detection log is how ADR-0015 proves that no connection is held over 2 s. Having both in place makes the ADR easier to defend.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| analysis | 2026-11-14 | approved | Created from tx-00 analysis decision 5. `analysis.md`: OSIV off, pool 5/2/3000 ms/leak 2000 ms in base config, narrow 503 mapping; decisions: one task; values OK; leak detection always on; 503 yes; #5 out |
| plan | 2026-11-14 | approved | `plan.md`: 3 tests per service (OSIV bean absent, pool config, 503 on exhausted pool), properties block, narrow 503 handler; 2 code commits + 1 docs commit |
| patch | 2026-11-14 | proposed diff, awaiting review | Tests written and red in all 3 services (2 failures + 1 error each; wrapper confirmed `CannotCreateTransactionException`). Production change in `patch-proposed.diff` (6 files, +156), not applied; passes `git apply --check`, Spotless and `test-compile` |
| patch | 2026-11-14 | applied, green, awaiting commit approval | Diff approved and applied unchanged. `verify` green: order 42, product 27, user 26 tests. No OSIV or leak WARN. `patch.md` written |
| patch | 2026-11-14 | approved | Committed `97b7dca` on `review-findings` (one commit, Fahim chose option A). Not pushed |
| close | 2026-11-14 | done, awaiting approval | Code review: 2 minor + 2 suggestions; security review: 1 info. Manual run of all 3 services: OK; Postgres stopped → 503 "busy" (code review Finding 1 confirmed, now #31). #4/#29 marked Done (new Status column, sections kept). Docs committed: pending approval |
| close | 2026-11-14 | docs committed | `3c5ab3a` docs: record DB connection settings, mark findings #4 and #29 done. Not pushed |
| close | 2026-11-14 | approved | PR #8 green after `0cbbb6b`; commits pushed by Fahim |
| drill | 2026-11-14 | done | Q1–Q3 answered; verdict: pass, lead with the principle + a number, not only the local context |
| done | 2026-11-14 | done | Moved to `tasks/completed/`. Unblocks `tx-00-adr-no-transactional` |
