# #30 part 0: ADR "no @Transactional" + move class-level annotations to methods

| | |
|---|---|
| Reference | secure-shop finding #30 (part 0 of the breakdown) |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | see Task |
| Depends on | `osiv-off-hikari-config` (#4 + #29), done 2026-11-14 (`97b7dca`, `3c5ab3a`) |
| Related | All tx-* tasks depend on this; #2 (its planned ADR is replaced), #8, #21 |
| Stage | done |
| Created | 2026-11-08 |

## Task

Write the ADR for finding #30: services don't use `@Transactional`; each repository call commits on its own; a failed operation leaves a row status + reason and a log line instead of a rollback. Settle the trade-offs listed in #30: local multi-row writes (exception or status rule), read consistency, lost updates (#8), status columns per aggregate, retention of failure rows.

Patch, behaviour-neutral: replace the class-level `@Transactional` on `OrderService` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:21`) and `ProductService` (`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:13`) with the same annotation on each public method, so each per-method task can remove its own annotation without changing the others. `ProfileService` already annotates per method.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-00-adr-no-transactional` |
| analysis | 2026-11-14 | done, awaiting approval | `analysis.md`: Option A (narrow exception for local multi-row writes) + annotation move; 7 decisions open (7th from the readOnly side question); #4 (OSIV off) must precede `tx-order-create` |
| analysis | 2026-11-14 | blocked | Fahim: do #4 (OSIV off) and #29 (Hikari) first, so ADR-0015 has its precondition and its check in place (answers decision 5). Resume at the analysis gate with decisions 1–4, 6, 7 |
| analysis | 2026-11-14 | unblocked, awaiting approval | `osiv-off-hikari-config` done: OSIV off + leak detection in place. Gate still open: decisions 1–4, 6, 7 in `analysis.md` |
| analysis | 2026-11-22 | revised, awaiting approval | Facts refreshed after PR #8/#9 (OSIV off, Hikari, #31 503 split); decision 5 closed; decision 8 added (stuck `PENDING` rows when the failure can't be recorded); #33 request ID added to logging fields. Gate open: decisions 1–4, 6, 7, 8 |
| analysis | 2026-11-22 | approved | Fahim: 1 B (no exception, overrides rec. A), 2a, 3a, 4a, 6a, 7 no exception, 8a. Recorded in `analysis.md` → Decisions taken |
| plan | 2026-11-22 | done, awaiting approval | `plan.md`: Option B + annotation move; ADR-0015 outline; 3 target-repo commits; no migrations |
| plan | 2026-11-22 | approved | Fahim kept the annotation move (method-level annotations are temporary; each `tx-*` task removes one) |
| patch | 2026-11-22 | proposed, awaiting review | No new tests (behaviour-neutral, see plan step 1). `patch-proposed.diff`: 5 files, +126 −2; `git apply --check` OK on clean `review-findings` @ `21f001b` |
| patch | 2026-11-22 | diff approved, applied, green | Order 45/45, Product 30/30 `verify`. `patch.md` written. Commits awaiting approval |
| patch | 2026-11-22 | ADR revised before grading | Reviewer objection ("C + a status column gives both fixes, why ban?"): Fahim keeps B. ADR-0015 gains option C+ (C + status column) with its rejection reason, a "why B over C+ and A" paragraph, a write-per-method atomicity table in Context, and Option A (`*Writer` allow-list) as the named successor in the revisit trigger. Re-grade in a fresh session |
| patch | 2026-11-22 | graded: round 1 8/10 ACCEPT PENDING DEFENSE; round 2 8.5/10 REVISE | Defense failed: in-flight vs business `PENDING` not separated. Revised: status model splits in-flight (`CREATING`, `DELETE_PENDING`), outcome (`FAILED`, `REJECTED`, `DELETE_FAILED`) and business values; in-flight/outcome are system-owned (`PUT` must refuse them); stuck-row query uses in-flight values + 1 min threshold; separate `operation_state` column rejected. Propagated to findings #2/#30, `tx-order-create`, `tx-order-update`. Re-grade + defense in a fresh session |
| patch | 2026-11-22 | graded: round 3 9/10 ACCEPT, defense passed | Fahim added: terminal order outcomes, nullable prices with a status-tied `CHECK`, `update` before `create` in the migration path, two Verification lines. Claude's consistency fixes afterwards: "three kinds" heading; `DELETE_FAILED` made the one retryable outcome (it contradicted "terminal"); Reversal now names the data step for restoring `NOT NULL`. Propagated to `tx-order-create` (depends on `tx-order-update`), `tx-order-update`, `tx-profile-delete`. Index score 9. Commits awaiting approval |
| patch | 2026-11-22 | committed, PR open | `f7bc552`, `9a36719`, `b09a2c6` on `review-findings`; PR #10 to `main`, Fahim merges. Next: stage 4 (Verify & close) |
| patch | 2026-11-22 | approved | PR #10 merged (`1a02b7e`) |
| close | 2026-11-22 | done, awaiting approval | `close.md`: code review 1 suggestion (intended, tracked); ADR 9/10 defense passed; #30 stays Open until `tx-99`; ADR stays `Proposed` until the step 2 closing PR; no new findings (Spotless is checked in CI) |
| close | 2026-11-22 | approved | |
| drill | 2026-11-22 | done | 1 pass, 1 partial, 1 missed. Finding #34 (order idempotency) added. Task done, moved to `completed/` |
