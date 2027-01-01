# #30: ProfileService.getBySub without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:77` |
| Depends on | tx-00-adr-no-transactional |
| Related | ADR-0004 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`getBySub` (`backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:77`) is `@Transactional(readOnly = true)`. Remove the annotation; decide how a profile in a pending or failed delete state (from tx-profile-delete) reads.

ADR-0015 (2026-11-22) has no exception, `readOnly` included: the annotation is removed with no replacement. The repository call runs in its own `readOnly` transaction; reads that must agree use one query (join or fetch join).

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProfileService.getBySub(String)` from `STILL_TRANSACTIONAL` in `user-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-profile-get-by-sub` |
