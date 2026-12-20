# Plan — #30 part 0: ADR "no @Transactional" + move class-level annotations to methods

## Approach
**Option B plus the annotation move** (analysis → Decisions taken, 2026-11-22):
- **ADR-0015**, `Proposed`, `Impact: high`, Category `architecture`, Step 2. Services don't use `@Transactional` at all, with **no exception**: not for multi-row writes, and not for `readOnly` reads. Each repository call commits on its own, `open-in-view=false` is part of the rule, and a failure is recorded as row status + reason + a log line instead of a rollback.
- **Status model:** failed rows are listed with their status (2). They are kept until a revisit trigger fires (3). Stuck `PENDING` rows are detected only: an ERROR log line plus a `status_changed_at` threshold (8).
- **RLS and ADR-0005 effects** are stated only in ADR-0015 (6).
- **Behaviour-neutral prep:** in `OrderService` and `ProductService`, the class-level `@Transactional` moves onto each public write method. Each per-method `tx-*` task can then delete one line. No annotation is removed in this task.

## Steps
1. **Test first: none new, on purpose.** The annotation move changes no behaviour, so there is no test that fails today and passes after. The check is that the existing suites stay green without changes:
   - order-service: `OrderServiceTest`, `OrderOwnershipTest`, `OrderProductLookupTest`, `OrderControllerSecurityTest`, `PoolTimeoutTest`, `OrderServiceApplicationTests`, `TokenValidationTest`, `GlobalExceptionHandlerTest`
   - product-service: `ProductServiceTest`, `ProductControllerSecurityTest`, `PoolTimeoutTest`, `ProductServiceApplicationTests`, `TokenValidationTest`, `GlobalExceptionHandlerTest`

   Pinning the annotations in a test would be deleted again by the per-method tasks, and `tx-99` (ArchUnit) is the real guard.
2. **`backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java`:**
   - delete the class-level `@Transactional` (`:21`)
   - add `@Transactional` on `create` (`:32`), `update` (`:60`) and `delete` (`:68`)
   - leave the `readOnly` ones on `getAll` (`:48`) and `getById` (`:53`) as they are

   Self-invocation (`update`/`delete` → `getById` via `this`) behaves exactly as before.
3. **`backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java`:** the same change. Class `:13` goes, and `@Transactional` is added on `create` (`:22`), `update` (`:41`) and `delete` (`:50`). The `readOnly` ones at `:31` and `:36` stay.
4. **`docs/adr/0015-no-transactional-failures-recorded-as-state.md`**, in the repo's MADR format:
   - **Header:**
     - Status `Proposed`, Date 2026-11-22, Category `architecture`, Impact `high`, Deciders Fahim, Step 2 (review findings)
     - Drivers: #30, #2, #1, #22, T18, T21
     - Supersedes `—`
   - **Context:**
     - class-level `@Transactional` holds a connection from method start to end, including `productClient.fetchProduct` (`OrderService.java:33`, T18)
     - a rollback erases every trace of a failed attempt
     - Keycloak and Product calls were never in a DB transaction anyway (`ProfileService.register`)
   - **Drivers:** connection hold under slow dependencies, a visible failure history, one rule that can be enforced (ArchUnit), and staying honest about what a local transaction never covered (remote calls, lost updates).
   - **Options:**
     - B, no `@Transactional` and no exception: chosen
     - A, no `@Transactional` with a narrow local multi-statement exception: rejected, two rules and an allow-list in `tx-99`, and nothing needs it today
     - C, keep transactions and ban only remote calls inside them (the original #2 ADR): rejected, no trace of failures
     - D, do nothing: rejected, T18 stays open
   - **Decision outcome:**
     - each repository call commits on its own; `spring.jpa.open-in-view=false`
     - every write method calls `save`/`delete` explicitly, with no reliance on dirty checking
     - status model: a `status` column on the aggregate, `PENDING` → a terminal success value, or `FAILED`/`REJECTED`, with `failure_reason` and `status_changed_at`; each aggregate's concrete values and migration are decided in its own task (`tx-order-create`, `tx-profile-delete`)
     - failed rows are listed with their status, and retention is keep-for-now
     - a failure log line at WARN/ERROR carries the aggregate id, owner `sub`, status, failing dependency and cause, plus the request ID once #33 adds it
     - stuck `PENDING` rows (DB down, or a crash mid-operation) are found by `status_changed_at` older than a threshold and logged at ERROR, with no reaper yet
     - reads that must agree use one query (join / fetch join), never a method transaction
   - **One-minute answer**, three sentences: the rule, the main reason (no connection held across remote or slow code, failures stay visible), and the main cost (no atomic multi-row writes, and stuck `PENDING` rows when the failure itself can't be written).
   - **Consequences and residual risk:**
     - no atomicity across two writes: today every write is one row, so nothing breaks
     - two reads can see different snapshots (accepted, single-row reads)
     - lost updates are #8's job (`@Version`), because a transaction never protected against them
     - stuck `PENDING` rows: an ERROR log line, with alerting in step 6
     - failure rows grow
     - row-level security (the ADR-0003/0004 migration path) would need `SET LOCAL` inside every repository call's transaction, via a connection-preparing hook
     - ADR-0005's consequence "the HTTP call runs inside the database transaction" becomes stale once `tx-order-create` lands. ADR-0005 is not edited; it is cited under Related
     - `save` on a detached entity becomes `merge`: a SELECT plus an UPDATE per write
   - **Verification:**
     - today: `<Service>ApplicationTests.openInViewIsOff`, `poolIsConfigured`, and `leak-detection-threshold=2000` in every service's `application.properties`
     - planned: the per-method `tx-*` tasks' tests (status rows on failure), and `tx-99`'s ArchUnit rule (no `@Transactional` on any class or method in `..service..` or `..controller..`)
   - **Migration path:** the per-method tasks in order, then `tx-99`. Reversal means re-adding the annotations, with no data migration needed except the status columns, which stay useful either way.
   - **Revisit triggers:**
     - a feature needs two rows written atomically, such as an outbox row with its entity, or order lines: a superseding ADR, likely Option A's exception or a Saga orchestrator
     - stuck `PENDING` rows show up in step 6 observability: a reaper
     - a failure table passes 1 M rows: a retention rule
     - row-level security is adopted
   - **Related:** ADR-0003, 0004, 0005, 0008; findings #1, #2, #4, #8, #21, #22, #29, #31, #33.
   - **Review record:** empty, to be filled by the grading run in a fresh session.
5. **`docs/adr/README.md`:** add the index row `| [0015](0015-no-transactional-failures-recorded-as-state.md) | No \`@Transactional\`; failures recorded as state | architecture | high | Proposed | — | 2 (review findings) |`.
6. **`.review/best-practice-findings/README.md`:**
   - #30 block: add a progress line ("ADR-0015 drafted, Proposed; class-level annotations moved to methods, commit …"). It stays Open until `tx-99`.
   - #1 and #2 blocks: add "Decided by ADR-0015" lines, as #30's "When done" asks. The ADR replaces #2's planned ADR.

## Migrations / config
None. The status columns and their Flyway scripts belong to `tx-order-create` and `tx-profile-delete`.

## Docs to update
- **New ADR-0015 and its index row** (steps 4–5).
- **Findings file:** #30 progress line; #1 and #2 point to the ADR (step 6).
- **Threat model:** no status change. T18 and T21 are fixed by `tx-order-create` and `tx-profile-delete`, which update the register then. Not edited here.
- **ADR-0003, 0004 and 0005:** not edited (decision 6).
- **Task docs (Interview-Preparation):** `tx-99-archunit-no-transactional/task.md` drops the "(outside the ADR's exception, if it has one)" clause and becomes a plain ban. Each `tx-*-get*` task gets a note that its `readOnly` annotation is removed with no replacement (decision 7).

## Commits
Target repo `secure-shop-platform`, branch `review-findings`:
1. `refactor(order,product): move class-level @Transactional onto each write method`
2. `docs(adr): add ADR-0015, no @Transactional, failures recorded as state`
3. `docs(review): link findings #1, #2, #30 to ADR-0015`

Interview-Preparation `main`: `docs(tasks): tx-00 analysis decisions and plan` (plus the patch/close docs later).

## Risks and rollback
- **Proxy coverage changes after the move.** Not expected: both classes have only public methods, so a class-level annotation covered exactly those (analysis → Current behaviour). The suites in step 1 are the check. Rollback: revert commit 1.
- **ADR grading.** Claude drafts the ADR, so the score must come from `/architecture-kata-reviewer adr docs/adr/0015-…` in a **fresh session**. `Impact: high` also needs Fahim's drill-mode defense. Below the pass mark (8), the ADR is revised in this task's stage 4, not merged as is.
- **The ADR conflicts with an Accepted ADR.** It doesn't change any decision in 0003, 0004 or 0005 (it only cites them), so no `Supersedes` is needed. The grader checks this.

## Out of scope
- Removing any `@Transactional`: the 14 per-method `tx-*` tasks.
- Status columns and migrations: `tx-order-create`, `tx-profile-delete`, and the other write tasks as needed.
- The ArchUnit rule: `tx-99-archunit-no-transactional`.
- A reaper for stuck `PENDING` rows: revisit trigger in ADR-0015 (decision 8), with alerting in step 6.
- The request ID in logs and errors: finding #33 (with #7).
