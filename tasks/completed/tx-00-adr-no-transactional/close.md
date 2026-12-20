# Close — #30 part 0: ADR "no @Transactional" + move class-level annotations to methods

## Review
- **Code:** `java-scoped-code-review`, diff scope, `21f001b..1a02b7e`, backend only (`OrderService`, `ProductService`). 1 finding: 0 blocker, 0 major, 0 minor, 1 suggestion.
  - Finding 1, SUGGESTION: `OrderService#create` (`OrderService.java:31`) still holds a connection across `productClient.fetchProduct`. This is intended: the prep is behaviour-neutral, and T18 / #2 are fixed by `tx-order-create`. Accepted, no action.
  - Also checked: the method-level annotations have the same attributes as the class-level one; both classes have only public methods, so no method gains or loses a transaction; self-invocation (`update`/`delete` → `getById`) is unchanged existing behaviour; the `Transactional` import is still used.
- **ADR:** `architecture-kata-reviewer` ADR mode, in fresh sessions (Claude drafted the ADR):

  | Round | Score | Verdict |
  |---|---|---|
  | 1 | 8/10 | ACCEPT PENDING DEFENSE |
  | 2 | 8.5/10 | REVISE: defense failed, in-flight vs business `PENDING` not separated |
  | 3 | 9/10 | ACCEPT, defense passed |

  Round 1's objection (C + a status column) led to option C+, the atomicity table and a named successor (A). Round 2 led to the three-kind status model. Fahim then added terminal outcomes, nullable prices with a status-tied `CHECK`, and `update` before `create`. Claude fixed three consistency points afterwards (see `patch.md`).

## Manual check
Not run. The change is behaviour-neutral: annotations only, no endpoint behaviour changes. The full suites are the check: order-service 45/45 and product-service 30/30 under `./mvnw -B -ntp verify`, `spotless:check` passing for both, and PR #10's CI green before merge.

## Docs updated
- `docs/adr/0015-no-transactional-failures-recorded-as-state.md`: new, `Proposed`, three review rounds recorded.
- `docs/adr/README.md`: index row 0015, score 9.
- `.review/best-practice-findings/README.md`: #1 and #2 have "Decided by: ADR-0015" (#2 notes `CREATING`, not `PENDING`); #30 has a progress line.
- **Threat model:** unchanged. T18 and T21 change status when `tx-order-create` and `tx-profile-delete` land.
- **Task docs:** `tx-order-create` (depends on `tx-order-update`; `CREATING`; price `CHECK`), `tx-order-update` (refuse system-owned statuses and terminal rows), `tx-profile-delete` (`DELETE_FAILED` retryable), the five `get*` tasks (`readOnly` removed, nothing in its place), `tx-99` (plain ban).

Merged: PR #10, `1a02b7e`, 2026-11-22.

## Source closed
Not closed, by design. Finding #30 stays **Open** until `tx-99-archunit-no-transactional`; this task is part 0 of its breakdown. The progress line in #30 records what part 0 delivered. Its "When done" items "ADR in `docs/adr/`" and "#1 and #2 reference the ADR" are now met.

**ADR status stays `Proposed`.** `docs/adr/README.md` → Status: "`Proposed` while its step is open, `Accepted` when the step's PR merges". PR #10 is a step 2 batch PR, and step 2 is still open, so 0015 flips to `Accepted` in the PR that closes step 2, together with any other step 2 ADRs (#3, #6, #7, #13).

## Follow-ups
- **Spotless and `verify`:** the plugin has no `<executions>` in any POM, so a local `./mvnw verify` doesn't check formatting. CI does, as its own step (`.github/workflows/build-service.yml:53`, `spotless:check` before `verify`), so there is no gap and no finding. Noted only so the question isn't raised again.
- **Next task:** `tx-order-update` before `tx-order-create` (ADR-0015 → Migration path; `tx-order-create` → Depends on). Already tracked in both `task.md` files.
- Nothing else new.
