# Close — #30 + status gap: order update (stock re-checked), confirm and cancel actions; no @Transactional

## Review
- **`architecture-kata-reviewer adr` on ADR-0016** (fresh session, 2026-11-28): **8/10, ACCEPT**, exactly the pass mark. Recorded in the ADR's review record and in `docs/adr/README.md`. Status stays `Proposed` until the step 2 closing PR.
- **`java-scoped-code-review`, diff scope** (`main...review-findings`, order-service main code; tests read as context only), 2026-11-28. 3 findings: 0 blocker, 0 major, 1 minor, 2 suggestions.

| # | Severity | Where | Finding | Outcome |
|---|---|---|---|---|
| 1 | MINOR | `Order.java` `onCreate` | `statusChangedAt` is set on create with `Instant.now()`, while every transition uses the `Clock` bean. `OrderConfig` says there is one time source, but there are two. No effect today (both are system UTC, and the cancel window is measured from the confirm time, which comes from the clock), but the stuck-`CREATING` check in `tx-order-create` will be measured from this creation timestamp | Deferred to `tx-order-create`, which rewrites `create` (`tx-order-create/task.md`) |
| 2 | SUGGESTION | `OrderService.cancel` | The "window closed" message uses `cancelWindow().toMinutes()`, which truncates: a 90 s window would read "1 minutes", and 45 s would read "0 minutes". Fine with the configured `30m` | Accepted, not fixed (Fahim, 2026-11-28) |
| 3 | SUGGESTION | `OrderService.update` / `OrderRepository.updateQuantity` | Two concurrent `PUT`s on the same `PENDING` order both pass the stock check, and the later one wins. The conditional update protects against status races only, not quantity against quantity | Recorded on #8 (lost updates) |

Checked with no finding:
- Ownership: every update is `WHERE id AND user_sub`, and the re-read gives 404, not 409, for another user's order.
- No connection is held during the Product call.
- The unreadable-body 400 doesn't echo the payload.
- `ProductSnapshot` stays tolerant of unknown fields.
- V3 is additive.

## Manual check
Not run. A real request needs the full stack (Keycloak, product-service, gateway, Postgres). `OrderStatusTransitionsTest` runs the same HTTP paths against Postgres in Testcontainers (10 tests, part of the 74/74 green `verify` from stage 3). The Postman collection has the new Confirm and Cancel requests for a manual run later.

## Docs updated
| File | Change |
|---|---|
| `docs/adr/0016-…md` | Review record round 1: 8/10 ACCEPT (written by the grading session) |
| `docs/adr/README.md` | Score for 0016 changed from `—` to 8 (written by the grading session) |
| `docs/threat-model/risk-register.md` | T15 → `Verified`. Residual 10 Medium (the owner still self-confirms), Fixed in moved 6 → 2 with a reason, evidence = 5 `OrderStatusTransitionsTest` tests |
| `docs/threat-model/stride/order-service.md` | T15 Control today (actions, conditional updates, strict JSON, stock re-check) and Gap (self-confirm until payment; check, not reservation, T16) |
| `docs/threat-model/changelog.md` | 2026-11-28 entry: T15 moved and verified, T14 evidence renamed |
| `.review/best-practice-findings/README.md` | #30 progress note (stays Open until `tx-99`); #8 progress note, orders only (stays Open) |
| `tasks/completed/tx-order-create/task.md` | V3 already adds `status_changed_at`; the dependency is met on merge; review finding 1 |

Done in stage 3: service docs, architecture, Postman, ADR-0015/0005 wording, T14 evidence.

## Source closed
Finding #30 is a breakdown parent, so it stays 🔲 Open, with a progress note (13 method tasks and `tx-99` remain). Finding #8 also stays Open, with a note on what the conditional updates do and don't cover. T15 is closed as `Verified` with test evidence.

## Follow-ups
- Review finding 1 → `tx-order-create/task.md`.
- Review finding 3 → finding #8 (progress note).
- Product removed → `REJECTED` → `tx-order-create/task.md` (from the stage 3 review).
- ADR-0015 and ADR-0016 → `Accepted` in the step 2 closing PR (memory rule; ADR index).
