# Close — OrderService.create: Product call first, no connection held, row only for a placed order

## Review
`java-scoped-code-review diff 16` (2026-11-29): 4 findings (0 blocker, 0 major, 1 minor, 3 suggestions). Fahim's call: keep all of them as tracked findings, fix later.

| # | Severity | Finding | Tracked as |
|---|---|---|---|
| 1 | MINOR | The `503` body names the bad field of an invalid Product reply (SB-API-03) | **#36**, step 6a (with #7 `ProblemDetail`) |
| 2 | SUGGESTION | Confirm now waits on Product up to 5 s like `PUT`: a request thread is held, there is no circuit breaker, about 40 Product-dependent requests/s with 200 threads (SB-IO-08/09) | **#37**, step 6c |
| 3 | SUGGESTION | One ERROR stack trace per failed create during an outage (GEN-OBS) | **#38**, step 6c (metric instead) |
| 4 | SUGGESTION | `Order.place` is the only correct way to build an order, but the public constructor and setters remain; `@PreUpdate` still uses `Instant.now()` (SB-JPA-10) | Added to **#35** (same fix), step 6a |

Checked, no finding: ownership in `reject` and in confirm's pre-read; a concurrent confirm / cancel during the Product call; `ProductClient` null-safety and that a `404` isn't swallowed; single logging (no log-and-rethrow); the V5 constraint name.

`spring-api-security-review` was not run separately. The security-relevant changes are T38's reply checks and the ownership checks above. Both were covered in the review, and authorization rules are unchanged.

## Manual check
Not run against a running stack (Gateway + Keycloak + Product Service). The behaviour that matters is covered by integration tests on real Postgres: T18's pool-of-1 test, the "writes nothing" row counts, and the migrations on a fresh container. CI `build / order-service` passed on PR #16.

## Docs updated
- **ADR-0015** (revised 2026-11-29, still `Proposed`):
  - New section "Order create: insert after the Product call" (B1 vs B2, why B2).
  - Status model: orders have no in-flight value; their only outcome value is `REJECTED`.
  - Prices stay `NOT NULL` with V4's `CHECK`. Logging fields for a failed create. Stuck-row detection for profiles only.
  - New one-minute answer. Consequences: T18 fixed, failed creates not in SQL (#38), step 5 compensation.
  - Verification with test names. Migration path with done items. Reversal. New revisit trigger: failed-create analysis → reconsider B1.
  - Review record: round 4 pending.
- **ADR-0016** (updated 2026-11-29):
  - Rules table: product gone on `PUT` / confirm → `REJECTED`, 409. The system-owned row is now `REJECTED` only.
  - Confirm checks the product first (existence only).
  - `reject` is the fourth conditional update. Negative: confirm waits on Product (#37).
  - Verification gets the new tests. Migration path mentions PR #16 / V5.
- **Threat model:**
  - `risk-register.md`: T18 → `Verified` (residual 9 Medium, `CreateOrderConnectionTest`); T38 note updated (control added, still Open); T16 note on `reserve-stock` compensation.
  - `stride/order-service.md`: T18 control and gap. `stride/data-flows.md`: T38 control and gap.
  - `changelog.md`: 2026-11-29 entry.
- **Findings:**
  - #2 and #22 → `Done 2026-11-29 (67931e6)`, each with a `**Status:**` line, `git mv` to `done/`, index rows updated.
  - #30: progress pointer.
  - #34: `CREATING` wording replaced (no in-flight order row).
  - #35: finding 4 added.
  - #36, #37, #38 created, indexed and scheduled.
- `docs/services/order-service.md`:
  - Endpoint table (create errors, `REJECTED` on `PUT` / confirm).
  - `failureReason` in the response.
  - "Placing an order": no connection held, reply checks, error / log table.
  - Status table row `REJECTED`, confirm's Product check.
  - Migrations V4 and V5.
- `README.md` roadmap, step 2 row: 38 findings, 5 done; order create done; left in step 2: `tx-99` part 1, #18 + #19.
- Interview-Preparation:
  - `project-ideas/03-service-to-service-m2m-security/requirements.md`: the `reserve-stock` compensation note.
  - `tasks/tx-order-get-all/task.md`: no `CREATING` / `FAILED` rows, `REJECTED` listed.

## Source closed
- Findings #2 and #22: Done, moved to `done/` (kept, not deleted).
- #30 stays Open (breakdown parent; 12 method tasks and `tx-99` left); it got a progress pointer.
- T18 `Verified` with its test.

## Follow-ups
- #36, #37, #38 (new findings) and the #35 addition, all in `.review/best-practice-findings/`.
- `reserve-stock` compensation: T16 in the risk register and project #03's requirements.
- ADR-0015 round 4 re-grade: skipped by Fahim (2026-11-29), recorded in its review record. ADR-0015 and ADR-0016 stay `Proposed` and flip to `Accepted` in the step 2 closing PR.
