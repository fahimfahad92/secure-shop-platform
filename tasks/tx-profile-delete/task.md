# #30: ProfileService.delete, DELETE_PENDING / DELETE_FAILED status

| | |
|---|---|
| Reference | secure-shop finding #30 + #1 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30, #1 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:96` |
| Depends on | tx-00-adr-no-transactional |
| Related | #1 (profile delete can't roll back), ADR-0013 |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`delete` (`backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:96`) has no transaction: the row delete commits, then Keycloak `deleteUser` runs; a Keycloak failure leaves a login with no profile (#1). Target per #1's revised direction: mark `DELETE_PENDING`, call Keycloak, then delete the row; on a Keycloak failure set `DELETE_FAILED` with the reason. Needs a status column on `profiles`.

ADR-0015 (2026-11-22): `DELETE_PENDING` is the in-flight value and `DELETE_FAILED` the outcome, both system-owned. `DELETE_FAILED` is the one retryable outcome: a new delete request moves the same row back to `DELETE_PENDING` (one profile per user), logging the previous `failure_reason` first. Stuck rows: `DELETE_PENDING` older than the threshold.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-profile-delete` |
