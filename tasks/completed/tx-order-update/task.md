# #30 + status gap: order update (stock re-checked), confirm and cancel actions; no @Transactional

| | |
|---|---|
| Reference | secure-shop finding #30 |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Where | `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:60` |
| Depends on | tx-00-adr-no-transactional (done 2026-11-22) |
| Related | #8 (optimistic locking), T15 (client sets order status / quantity without stock check), ADR-0015, ADR-0016 (new), client-settable order status (architecture.md "Next plans") |
| Stage | done |
| Created | 2026-11-08 |

## Task

`update` (`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:60`) runs in the class-level transaction: read, change, save. Without the transaction, dirty checking no longer saves the entity at commit, so the explicit `save()` must stay and be the only write. Decide what a failed update records.

ADR-0015 (round 2 revise, 2026-11-22): `PUT /orders/{id}` must refuse the system-owned statuses (`CREATING`, `FAILED`, `REJECTED`) and must not move a row out of `CREATING`. It must also refuse any `PUT` on an order that is already `FAILED` or `REJECTED` (terminal; such rows may have no price, so `getUnitPrice().multiply(...)` would throw). Test both. Lands before or with `tx-order-create`. First step of the client-settable-status gap (`docs/architecture.md` → Next plans).

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-order-update` |
| analysis | 2026-11-22 | done, awaiting approval | `analysis.md`: removing `@Transactional` is safe (one UPDATE, explicit save). The guard needs the new values first: rec. Option A (this task adds `CREATING`/`FAILED`/`REJECTED`, `isSystemOwned`/`isTerminal`, V3 widening the CHECK + `status_changed_at`), 400 / 409, keep client-settable values. 5 decisions open |
| analysis | 2026-11-22 | revised, awaiting approval | Fahim: remove `status` from the request; status changes only via business actions (confirm, cancel); handle error statuses. Rec.: action endpoints in this task + ADR-0016; transition table in `Order`; quantity only in `PENDING`; error statuses refuse all actions (409); idempotent repeats; unknown fields → 400; V3 `status_changed_at`; new values stay in `tx-order-create`. 8 decisions open |
| analysis | 2026-11-22 | revised (2), awaiting approval | Fahim: confirm + cancel are enough, drop `update`. Rec. A′: remove `PUT /orders/{id}` (also closes the stock-check bypass, `order-service.md:123`), actions only. `DELETE` vs history noted for `tx-order-delete`. 7 decisions open |
| analysis | 2026-11-22 | revised (3), awaiting approval | Fahim: keep `PUT` (quantity) with a Product stock re-check; confirm/cancel endpoints (prefers PATCH); owner triggers until payment; cancel after confirm only within a window; idempotent repeats; all in this task, before create. New: detached `merge` can overwrite a concurrent status change, so rec. conditional `@Modifying` updates. Open: A price on PUT, B PATCH vs POST, C window length, D product gone, E ADR-0016 |
| analysis | 2026-11-22 | decisions recorded | A keep creation price, B POST, C 30 min window, D 409, E ADR-0016. Awaiting approval to plan |
| analysis | 2026-11-22 | approved | |
| plan | 2026-11-22 | done, awaiting approval | `plan.md`: conditional `@Modifying` updates, `PUT` quantity-only with a stock re-check, `POST` confirm/cancel, 30 min cancel window, V3 `status_changed_at`, strict JSON (unknown fields → 400), ADR-0016, T15 → Verified, 4 commits |
| plan | 2026-11-22 | approved | |
| patch | 2026-11-22 | proposed, awaiting review | Tests first: compile failure on the missing API. `patch-proposed.diff`: 23 files, +529 −25, `git apply --check` OK. Pre-check with the diff applied: order-service `verify` 74/74, spotless OK, no leak warnings (Docker started and stopped). Deviations listed for review: `setStatus` kept, `OrderConfig` name, `OrderProductLookupTest` + ADR-0005 / T14 evidence, T15 + findings moved to stage 4 |
| patch | 2026-11-22 | review: change discussed, deferred | Fahim: product removed should reject the order (1a confirm checks too, 2a 409, 3a code + message), but in `tx-order-create`, not here. Recorded in `tx-order-create/task.md`. Diff unchanged |
| patch | 2026-11-22 | diff approved, applied | No commit yet: Fahim wants ADR-0016 reviewed first |
| patch | 2026-11-22 | applied, green, not committed | `verify` 74/74, spotless OK, no leaks. `patch.md` written. Waiting for the ADR-0016 review (fresh session) and the ADR-0015 status question |
| patch | 2026-11-22 | committed, pushed, paused | 4 commits on `review-findings` (`80b9880`…`3f03998`), no PR. **NEXT (resume here):** grade ADR-0016 in a fresh session: `cd "D:\Rnd Projects\secure-shop-platform"` → `claude` → `/architecture-kata-reviewer adr docs/adr/0016-order-status-changes-only-through-actions.md`; the review table goes into its review record. Then `/task-workflow tx-order-update`: revise if needed, fill in the index score, then stage 4 (T15 → Verified, findings #30/#8, changelog), then a PR to `main` |
| close | 2026-11-28 | done, awaiting approval | ADR-0016 graded 8/10 ACCEPT (fresh session). `java-scoped-code-review` diff: 1 minor (create time via `Instant.now()` not `Clock` → `tx-order-create`), 2 suggestions (cancel message `toMinutes` truncation: decision; concurrent PUTs last-write-wins → #8). T15 → Verified (residual 10 Medium), #30/#8 progress notes, changelog. Manual check not run (Testcontainers ITs cover the paths). Commits not made yet: awaiting approval |
| close | 2026-11-28 | approved | T15 residual 10 Medium OK; finding 2 accepted, not fixed; commits approved, Claude to commit and push both repos |
| drill | 2026-11-28 | in progress | One-minute answer written; Q1 asked |
| drill | 2026-11-28 | done | 1 pass, 2 partial. Folder moved to `tasks/completed/` |
