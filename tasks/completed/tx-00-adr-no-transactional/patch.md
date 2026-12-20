# Patch — #30 part 0: ADR "no @Transactional" + move class-level annotations to methods

## What changed
| File | Change |
|---|---|
| `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java` | Class-level `@Transactional` removed; `@Transactional` on `create`, `update`, `delete`. `readOnly` on `getAll` / `getById` unchanged |
| `backend/product-service/src/main/java/com/fahim/productservice/service/ProductService.java` | Same: class-level annotation removed, put on `create`, `update`, `delete`; `readOnly` getters unchanged |
| `docs/adr/0015-no-transactional-failures-recorded-as-state.md` | New ADR, `Proposed`, `Impact: high`, Option B (no exception), decisions 2, 3, 6, 8 from the analysis |
| `docs/adr/README.md` | Index row for 0015: Proposed, score `—` |
| `.review/best-practice-findings/README.md` | #1 and #2: "Decided by: ADR-0015" line. #30: progress line; stays Open until `tx-99` |

Task docs (Interview-Preparation):
- `tx-99-archunit-no-transactional/task.md`: the rule is a plain ban with no allow-list.
- `tx-order-get-all`, `tx-order-get-by-id`, `tx-product-get-all`, `tx-product-get-by-id` and `tx-profile-get-by-sub`: each notes that `readOnly` is removed with no replacement.
- `tx-order-get-all` also records that failed orders are listed with their status.

## Tests
- **No new tests**, as the plan's step 1 says: the change is behaviour-neutral and has no failing test to write first.
- **Results with the patch applied:**
  - order-service: `./mvnw -B -ntp verify` gave 45 tests, 0 failures, 0 errors, BUILD SUCCESS.
  - product-service: the same command gave 30 tests, 0 failures, 0 errors, BUILD SUCCESS.
- **Leak detection:** no `Apparent connection leak` warning in either log (`leak-detection-threshold=2000`).
- **Formatter:** `spotless-maven-plugin` (google-java-format, AOSP) is in both POMs, but no `<execution>` binds it to a phase, so `verify` doesn't run it. CI runs it as its own step (`.github/workflows/build-service.yml:53`). Run here by hand: `./mvnw -B -ntp spotless:check` passed for both services.
- **Environment:** Docker Desktop was started for Testcontainers and stopped afterwards. Ryuk removed the containers, and no `java` process was left.

## Proposed patch review
Approved by Fahim on 2026-11-22 with no changes. Before that, on the same day, Fahim asked whether the method-level annotations stay. Answer: no, each `tx-*` task removes one, and Fahim kept the plan. The diff was applied with `git apply`, unmodified.

## Deviations from the plan
- **ADR-0015 revised after the reviewed diff (2026-11-22):** the reviewer objected that "C + a status column" gives both fixes without a ban. Fahim kept B. Added: option C+ with its rejection reason, a "why B over C+ and A" paragraph, a write-per-method atomicity table in Context, and Option A (with a `*Writer` allow-list) as the successor named in the revisit trigger. Docs only; no code change.
- **ADR-0015 revised after round 2 (8.5/10, REVISE, defense failed, 2026-11-22):** in-flight state separated from business `PENDING` (order `CREATING`); system-owned statuses; stuck-row query on in-flight values with a 1-minute threshold; `operation_state` column rejected. Docs only.
- **Round 3 (9/10, ACCEPT, defense passed):** Fahim added terminal order outcomes, nullable prices with a status-tied `CHECK`, and `update` before `create`. Claude then fixed three consistency points (the "three kinds" heading, `DELETE_FAILED` retryable, Reversal data step). Docs only.

## Commits
Target repo `secure-shop-platform`, branch `review-findings`, pushed 2026-11-22, PR #10 → `main` (https://github.com/fahimfahad92/secure-shop-platform/pull/10):
- `f7bc552` — refactor(order,product): move class-level @Transactional onto each write method
- `9a36719` — docs(adr): add ADR-0015, no @Transactional, failures recorded as state
- `b09a2c6` — docs(review): link findings #1, #2, #30 to ADR-0015
