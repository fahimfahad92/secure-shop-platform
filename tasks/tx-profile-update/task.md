# #30: ProfileService.update without a transaction

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:84` |
| Depends on | tx-00-adr-no-transactional |
| Related | #8 (optimistic locking) |
| Stage | not started |
| Created | 2026-11-08 |

## Task

`update` (`backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:84`) is `@Transactional`: read via `getBySub`, change, save. Keep the explicit `save()`; decide what a failed update records.

Added 2027-01-01 (`tx-99` part 1): in the same commit, delete `ProfileService.update(String, UpdateProfileRequest)` from `STILL_TRANSACTIONAL` in `user-service`'s `TransactionalBanTest`. The test fails until the line is gone.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-profile-update` |
