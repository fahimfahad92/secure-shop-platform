# #30: ProfileService.register, record failures as state

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:37` |
| Depends on | tx-00-adr-no-transactional |
| Related | #1 (same pattern for delete), ADR-0013 (PII), T23 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`register` (`backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:37`) has no transaction already: Keycloak user first, then the profile row; on a profile failure it deletes the Keycloak user again (`compensate`) and only logs. Per #30, decide whether a failed or half-done registration leaves a row (e.g. `REGISTER_FAILED` with the `sub`) instead of a log line only, and what an orphaned Keycloak user records.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-profile-register` |
