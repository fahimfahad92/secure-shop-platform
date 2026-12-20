# Analysis — #30 part 0: ADR "no @Transactional" + move class-level annotations to methods

## Summary
Two services put `@Transactional` on the class, so every public method runs in one transaction. In `OrderService.create` that transaction holds a DB connection while it calls Product Service over HTTP (#2, T18). Fahim's decision (#30) is that services don't use `@Transactional`: each repository call commits by itself, and failures are kept as a row status plus a reason instead of being rolled back. This task writes that decision as ADR-0015. It also moves the class-level annotations onto each method, without changing behaviour, so that each per-method `tx-*` task can remove one annotation without touching the others. Recommendation: one ADR with a narrow exception for local multi-row writes, `Impact: high`, and `open-in-view=false` named as part of the rule. Its precondition, #4 + #29, landed on 2026-11-14 (`97b7dca`).

*Updated 2026-11-22: facts refreshed after #4, #29 and #31 were merged (PR #8, #9; `main` @ `21f001b`); decision 5 closed; decision 8 added (a failure that can't be recorded).*

## Current behaviour
All annotation sites in `backend/*/src/main` (verified with grep; no test references `@Transactional`):

| Class | Annotation | Effect today |
|---|---|---|
| `OrderService` | class `@Transactional` at `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java:21` | `create` (`:32`), `update` (`:60`) and `delete` (`:68`) are read-write transactions |
| | `@Transactional(readOnly = true)` at `:48`, `:53` | `getAll`, `getById` |
| `ProductService` | class `@Transactional` at `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java:13` | `create` (`:22`), `update` (`:41`) and `delete` (`:50`) are read-write transactions |
| | `@Transactional(readOnly = true)` at `:31`, `:36` | `getAll`, `getById` |
| `ProfileService` | method-level only: `@Transactional(readOnly = true)` at `backend/user-service/src/main/java/com/fahim/userservice/service/ProfileService.java:76` and `@Transactional` at `:83` | `getBySub`, `update`. `register` and `delete` have no annotation; the Javadoc at `:34` explains why `register` doesn't |

Facts that matter for the ADR:
- **The remote call happens inside the transaction.** `OrderService.create` calls `productClient.fetchProduct` at `:33`, inside the class-level transaction. That is the cause of #2 and T18 (`docs/threat-model/risk-register.md:48`, Open).
- **Self-invocation.** `update` and `delete` call `getById` through `this` (`OrderService.java:61`, `:69`; `ProductService.java:42`, `:51`). The proxy is bypassed, so `getById`'s `readOnly` does not apply there: it joins the caller's read-write transaction. Moving the annotations onto the methods keeps exactly this behaviour.
- **Only public methods exist.** On Boot 3.5.5 (Spring 6.2), class-level `@Transactional` also covers protected and package-private methods on CGLIB proxies. Neither class has any such methods, so after the move no method gains or loses a transaction.
- **Every write already calls `save()` / `delete()` explicitly.** Without a surrounding transaction the entity is detached between calls, so `save` becomes `merge`: a SELECT followed by an UPDATE. Nothing depends on dirty checking.
- **OSIV is off and the pool is explicit (since 2026-11-14, `97b7dca`).** All three services set `spring.jpa.open-in-view=false` (e.g. `backend/order-service/src/main/resources/application.properties:13`), guarded by `<Service>ApplicationTests.openInViewIsOff`. Hikari: `maximum-pool-size=5`, `minimum-idle=2`, `connection-timeout=3000`, `leak-detection-threshold=2000` (`:17-23`), guarded by `poolIsConfigured`. A pool timeout answers `503` + `Retry-After: 1`. Since #31 (`82e0c92`) the log tells WARN `DB pool exhausted` from ERROR `DB unreachable`.
- **Schema.** `orders.status` has a `CHECK (status IN ('PENDING','CONFIRMED','CANCELLED'))`, and `product_id`, `unit_price` and `total_price` are `NOT NULL` (`V1__create_orders_table.sql`). A PENDING-first order is saved before the price is known, so it needs a migration (nullable price columns, new statuses, `failure_reason`). That belongs to `tx-order-create`, but the ADR's status model has to allow it.

## Reproduction
Nothing to reproduce for the ADR itself. Evidence is the grep above and `OrderService.java:21` + `:33`. The connection-hold demonstration (`hikari.maximum-pool-size=2`, slow Product Service, 3 orders + 1 `GET /orders`, as in #2) belongs to `tx-order-create`. For the annotation move, the existing suites are the check: `OrderServiceTest`, `ProductServiceTest` and the integration tests must stay green.

## Root cause
Class-level `@Transactional` is the Spring default habit: "service = transaction boundary". It was never weighed against a method that makes a remote call. Questions #30 asks to understand first:
- **Repository calls without an outer transaction.** `SimpleJpaRepository` is annotated `@Transactional(readOnly = true)` at class level, and `save` / `delete` are `@Transactional`. With no outer transaction, each call opens, commits and releases its own. Inferred from the Spring Data docs and source, not run here: derived queries such as `findByUserSub` get the read-only default through the repository proxy.
- **`save()` and dirty checking.** Outside a transaction no persistence context outlives the call, so changes to a loaded entity are lost unless `save()` is called. That is already the case here.
- **Saga "compensate and record".** `ProfileService.register` already does this (`:43-50` plus `compensate`). #30 turns it into the rule.

What #30 does not say, found here (inferred, not run):
- **OSIV defeats part of the benefit.** With `open-in-view=true`, the request's `EntityManager` stays open. Spring's Hibernate adapter uses `DELAYED_ACQUISITION_AND_HOLD`, so the first query's connection is kept until the response is written. Today's `create` doesn't touch the DB before the Product call, so it is unaffected. A PENDING-first `create` would hold the connection through the Product call even without `@Transactional`. **Resolved:** #4 landed first (`97b7dca`). The ADR should still name `open-in-view=false` as part of the rule and cite `openInViewIsOff` under Verification, so that turning it back on reads as breaking ADR-0015.
- **A failure that can't be recorded** (added 2026-11-22). The status model assumes the DB is up when the failure happens. Two cases break that: the DB itself fails (the `FAILED` write hits the same 503 as the step that failed, #31), or the process dies between the `PENDING` insert and the final update. Either way the row stays `PENDING` with no reason. A transaction would have rolled it back, so this is the main thing the rule gives up, and the ADR must say how such rows are found: `status_changed_at` older than a threshold. Possible answers: a log line at ERROR and nothing more for now, or a reaper that marks them `FAILED` with reason `stale`.
- **ADR-0003/0004 migration path.** It says row-level security would need "`SET LOCAL` of the caller's `sub` per transaction" (`0003…md:80`, `0004…md:37`, `:95`). With one transaction per repository call, `SET LOCAL` would have to run inside each repository call's transaction (a connection-preparing hook), or RLS would fall under the ADR's exception. This is not a conflict with an accepted *decision*; it is a cost the new ADR should state.
- **ADR-0005** lists "The HTTP call runs inside the database transaction" as a consequence (`0005…md:71`). The new ADR makes that line stale. ADR-0005 is Accepted, so it is not edited; the new ADR names it under "Related".

## Blast radius
- **Code (this task):** two classes, annotation lines only. No behaviour change.
- **Decision (the ADR):** every service, now and later. It governs 14 per-method tasks, `tx-99` (ArchUnit) and findings #1, #2, #22, and it touches #8, #21, #33, T18 and T21. #4, #29 and #31 are done and are cited, not changed.
- **Risk if it is not written first:** the per-method tasks would make inconsistent choices on status names, reason columns, list visibility and logging fields.

## Options

**ADR content: what the rule says about multi-row writes**

| Option | Pros | Cons |
|---|---|---|
| **A. No `@Transactional`, with one narrow exception:** a local write that changes several rows in one service may use a transaction only if no remote call or slow code is inside it, and it is annotated on the method that does the write | Keeps atomicity where it is cheap and safe (order + lines, future outbox row + entity); the ArchUnit rule can allow it explicitly; matches how Saga literature splits local ACID from cross-service compensation | Two rules to learn; the exception can be abused unless the ArchUnit rule pins where it is allowed |
| B. No `@Transactional`, no exception: every multi-row write leaves a status that shows it is incomplete | One rule, trivially enforceable | Pushes status columns onto child rows and repair jobs for a crash between two local INSERTs, a problem a local transaction solves for free; an outbox (the stretch phase `register` mentions) is impossible without one |
| C. Keep transactions, ban only remote calls inside them (the original #2 ADR) | Smallest change; conventional Spring | Leaves no trace of failed attempts, which was the main reason for #30; Fahim already rejected it on 2026-11-08. Must still appear as the rejected option people will ask about |
| D. Do nothing | No work | T18 stays open; #1 and #2 stay unfixed |

**Prep patch**

| Option | Pros | Cons |
|---|---|---|
| **Move class-level `@Transactional` onto each public method** (OrderService: `create`, `update`, `delete`; ProductService: `create`, `update`, `delete`) | Each `tx-*` task removes exactly one line; diffs stay one-method-sized; behaviour identical | One extra small commit |
| Skip it and remove the class annotation in the first per-method task | One commit fewer | The first task changes all of its class's write methods at once, which breaks the one-method-per-task breakdown |

## Recommendation
**Option A plus the annotation move.** ADR-0015 "Services don't use `@Transactional`; failures are recorded as state" (Category: architecture, Impact: high, Step 2, Drivers: #30, #2, #1, T18, T21). It should cover:
- **The rule:** each repository call commits on its own. `spring.jpa.open-in-view=false` is part of the rule.
- **The exception:** a local multi-row write may use a transaction if there is no remote call or slow code inside it.
- **The status model:**
  - a status column on the aggregate (`PENDING` → terminal success, or `FAILED`/`REJECTED` with a reason)
  - `failure_reason` and `status_changed_at` columns
  - each aggregate's concrete values are decided in its own task
- **The logging fields:** aggregate id, owner `sub`, status, failing dependency, cause; plus the request ID once #33 adds it, so a `FAILED` row, its log line and the client's error can be joined.
- **Stuck `PENDING` rows:** how they are detected and what happens to them (decision 8).
- **Lost updates** are #8's job (`@Version`); a transaction never protected against them.
- **Read consistency:** accepted for single-row reads.
- **Rejected options:** C, and B.

What would change this: if Fahim wants zero exceptions (B), or if a future feature needs multi-row consistency across a remote call. The second case is the revisit trigger (outbox / Saga orchestrator).

## Side question: method-level `@Transactional(readOnly = true)` or none? (added 2026-11-14)

Asked by Fahim after the first analysis pass. Stack: Boot 3.5.5, Spring 6.2 `JpaTransactionManager`, Hibernate 6, HikariCP, pgjdbc, Postgres at its default `READ COMMITTED`. Behaviour comes from library source and docs, **not run here**; the check at the end confirms it.

### Does it hold the connection for the whole method? Yes, from the first line to the last
1. The proxy calls `JpaTransactionManager.doBegin` **before** the method body runs. It creates an `EntityManager` and calls `HibernateJpaDialect.beginTransaction`.
2. For `readOnly`, Spring's `HibernateJpaVendorAdapter` sets the connection handling mode to `DELAYED_ACQUISITION_AND_HOLD`. Then:
   - it takes the physical connection to prepare it (`DataSourceUtils.prepareConnectionForTransaction` → `con.setReadOnly(true)`)
   - Hibernate's resource-local `begin()` calls `setAutoCommit(false)` on it
   - so the connection is taken from Hikari at **transaction begin**, not at the first query
3. It is released at commit, when the method returns. Anything in the method that isn't a query also runs while the connection is held: mapping, logging, a `Thread.sleep`, a remote call.
4. With OSIV on (the default until `97b7dca` turned it off) it is worse. The request-scoped `EntityManager` keeps the connection after commit until the response is written, with or without the annotation.

Exception: Hikari `auto-commit=false` together with `hibernate.connection.provider_disables_autocommit=true`, or a `LazyConnectionDataSourceProxy`, delays the acquisition until the first statement. Neither is configured here.

### What `readOnly = true` actually buys
| Effect | With method-level annotation | Without it (repository's own transaction) |
|---|---|---|
| Hibernate skips dirty-check snapshots and sets flush mode `MANUAL` | yes, for the whole method | yes, per call: `SimpleJpaRepository` is `@Transactional(readOnly = true)` at class level. Inferred for derived queries such as `findByUserSub`; see the check below |
| Postgres rejects writes (`setReadOnly(true)` → read-only transaction) | yes | yes, per call (same inference) |
| One persistence context across several queries (first-level cache, lazy loading after the first query) | yes | no: each call gets its own. With OSIV off, touching a lazy association after the call throws `LazyInitializationException` |
| One consistent snapshot across several queries | **no** under `READ COMMITTED`: each statement sees its own snapshot. Only `isolation = REPEATABLE_READ` gives one | no |
| Connection held | the whole method | each query only (OSIV off) |
| Round trips | 1 transaction: begin, the queries, commit | 1 transaction per call. Same for a one-query method; more for a multi-query method |
| Works when called through `this` | no: the annotation is ignored (e.g. `update` → `getById` today) | n/a |

### Verdict for this codebase: don't use it
- `getAll`, `getById` (Order, Product) and `getBySub` (Profile) are **one query each**. The repository already gives that query a read-only transaction, so the method annotation adds nothing except a wider hold window. Today that window costs almost nothing; it grows as soon as someone adds code before the query.
- It would also need an allowance in the `tx-99` ArchUnit rule, which weakens a rule that is meant to be simple.
- **Where it would be right:** a method that does several reads that must agree (`readOnly = true, isolation = REPEATABLE_READ`), or that needs lazy loading across queries, with no remote call or slow code inside. That fits the Option A exception if it is worded as "a local multi-statement unit, read or write". Option B (no exceptions) would rule it out; a single JPQL query with a join or a fetch join is the alternative there.

### Check (planned for the per-method `get*` tasks, not run now)
- Turn on `logging.level.org.springframework.orm.jpa.JpaTransactionManager=DEBUG` and `org.springframework.transaction.interceptor=TRACE`, then call `GET /orders`. Without the annotation the log should show `Creating new transaction with name [...SimpleJpaRepository.findByUserSub]` or similar with `readOnly`, which confirms the inferred row above. If it doesn't, the derived queries run without a read-only hint, and the ADR states that instead.
- Hold window: `leak-detection-threshold=2000` is already set (#29). Put `Thread.sleep(3000)` before the query in a throwaway build. With the annotation the leak warning fires; without it, it doesn't.

## Decisions for the user
1. **Exception for local multi-row writes:** allow it, as in Option A (recommended), or none (Option B)?
2. **Failed rows in list endpoints** (`GET /orders`): should the ADR set the default "listed with their status" (recommended: the point of #30 is a visible history), "hidden", or leave it to each aggregate's task?
3. **Retention of failure rows:** keep them for now, with a revisit trigger such as a table-size threshold or step 6 observability (recommended), or define a purge rule now?
4. **`Impact: high`?** Recommended, because it crosses all services. It then needs a drill-mode defense before acceptance.
5. ~~**Order of work:** move #4 ahead of the per-method tasks.~~ **Answered 2026-11-14:** yes, #4 + #29 done first (`97b7dca`).
6. **RLS / ADR-0005 notes:** state both in ADR-0015's Consequences and Related rows, with no edit to 0003, 0004 or 0005. Agree?
7. **Exception wording** (from the side question): should Option A's exception be "a local multi-statement unit, read or write, with no remote call inside" (recommended: it covers reads that must agree with each other), or writes only?
8. **Stuck `PENDING` rows** (new 2026-11-22): when the failure itself can't be written (DB down, or a crash mid-operation), should the ADR (a) require only detection: an ERROR log line, and rows found by `status_changed_at` older than a threshold, with a reaper as the revisit trigger (recommended: no scheduler exists yet, and step 6 observability can alert on it), or (b) require a reaper now that marks them `FAILED` with reason `stale`?

## Decisions taken (Fahim, 2026-11-22)

| # | Decision | Answer | Note |
|---|---|---|---|
| 1 | Exception for local multi-row writes | **B: no exception** | Overrides the recommendation (A). Costs nothing today: every write method calls `save` or `delete` once (`OrderService.java:45`, `:65`, `:70`; `ProductService.java:28`, `:47`, `:52`; `ProfileService.java:48`, `:89`, `:98`). A future multi-row write needs a status per partial state, or a superseding ADR (revisit trigger: an outbox, order lines) |
| 2 | Failed rows in list endpoints | **a: listed with their status** | |
| 3 | Retention | **a: keep, revisit on a trigger** | |
| 4 | `Impact: high` | **a: yes** | Needs a drill-mode defense before acceptance |
| 5 | #4 + #29 first | yes (2026-11-14) | Done, `97b7dca` |
| 6 | RLS / ADR-0005 notes | **a: in ADR-0015 only** | 0003, 0004, 0005 unedited |
| 7 | Exception wording | **no exception** | Follows from 1. Reads that must agree use one query (join / fetch join); no `readOnly` method transactions either |
| 8 | Stuck `PENDING` rows | **a: detect only** | ERROR log + `status_changed_at` threshold; reaper is the revisit trigger |

The recommendation above (Option A) is superseded by decision 1: the plan follows **Option B plus the annotation move**. The `tx-99` ArchUnit rule becomes a plain ban, with no allow-list.

## ADR needed?
**Yes, this task is the ADR.**
- **Hard to reverse:** it affects every service and the data model (status columns).
- **Real alternatives:** options B and C.
- **Will be questioned:** "why not just `@Transactional` like every Spring app?"
- **Replaces** the ADR planned for #2. No Accepted ADR is superseded: 0005's consequence line and the RLS path in 0003/0004 are referenced, not changed.
- **Status `Proposed`** until the step 2 PR. The grading run happens in a fresh session, because Claude drafts it.
