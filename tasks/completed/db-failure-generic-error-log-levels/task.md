# #31: generic client error on DB failures, log level tells busy from outage

| | |
|---|---|
| Reference | secure-shop finding #31 (Fahim, 2026-11-14: "client should not get database specific error. it should be generic system error but log level should be different so devs can know what is going on") |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #31 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Depends on | — (builds on `osiv-off-hikari-config`, commit `97b7dca`) |
| Related | #29, #7 (one error shape), T18; `ci-testcontainers-docker-api` (CI must be green to see this task's checks) |
| Stage | done |
| Created | 2026-11-14 |

## Task

From #31: `GlobalExceptionHandler#handleNoTransaction` (order, product, user) answers every Hikari pool timeout with `503` "Database busy, try again" and logs it at WARN. That includes a timeout caused by Postgres being down (seen on 2026-11-14: `Connection refused`). The Javadoc claims an outage stays a `500`. The `500` branch has no test.

Fahim's direction:
- the client gets a generic system error with no database wording, whatever the cause
- the log level differs, so developers can tell a busy pool from an outage

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| analysis | 2026-11-14 | approved | `analysis.md`: classify by Hikari cause; decisions: 503 for outage, "Service temporarily unavailable, try again later", Retry-After 1, ERROR + stack |
| plan | 2026-11-14 | approved | `plan.md`: GlobalExceptionHandlerTest (busy/outage/other + log level) + PoolTimeoutTest message; findPoolTimeout; review stop on the diff; docs + #31 Done in stage 4 | Fahim: no stack in the client response, made an explicit test rule |
| patch | 2026-11-14 | proposed diff, awaiting review | Tests red in all 3 (3 failures each: 2 message, 1 log level; 500 test green = pins behaviour). `patch-proposed.diff`: 3 handlers, +108 −54, not applied; Spotless + test-compile OK; `git apply --check` OK |
| patch | 2026-11-14 | applied, green, awaiting commit approval | Diff applied unchanged; verify: order 45, product 30, user 29 (each +3 handler tests) |
| patch | 2026-11-14 | approved | Committed `82e0c92`; pushed by Fahim, CI green |
| close | 2026-11-14 | approved | Reviews: 0 defects, 1 accepted suggestion, 0 security. Manual: healthy 200, Postgres stopped 503 generic + ERROR DB unreachable + PSQLException, restart 200; all shut down. Docs + #31 Done edited, committed `28106fb` |
| drill | 2026-11-14 | done | Q1–Q3 answered; verdict: pass (strongest); gaps: correlation ID, numbers, short Q3 |
| done | 2026-11-14 | done | Moved to `tasks/completed/` |
