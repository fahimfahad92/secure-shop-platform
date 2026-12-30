# Close — Fail-closed security rules

## Review
Read through by hand by Claude, the author of the change, so not an independent review. `java-scoped-code-review` and `spring-api-security-review` are not installed on this machine.

| Checked | Result |
|---|---|
| Every controller route has a rule | Yes: 7 in Order, 5 in Product, 4 in User |
| Services and Gateway agree on the public product reads | Yes, same two patterns. The Gateway's two configs share one constant |
| Error dispatch exposes nothing | `ErrorDispatchTest` checks that the exception message isn't in the body and that a direct `/error` call answers `401` |
| Protection removed anywhere | None: every existing route keeps the rule it had |

No findings to fix.

## Manual check
**Not run.** The full-stack check (real Keycloak, login through the Gateway, order flow, Order → Product) was offered before the commits and skipped by the user on 2026-12-30. What stands in for it: 204 automated tests, with real Postgres and real HTTP for the error cases, but with test-signed tokens and a stub behind the Gateway.

## Docs updated
| File | Change |
|---|---|
| `docs/adr/0003-*.md` | Rules, residual risks and Verification match the code; digits-only ids and the error dispatch recorded; "Scheduled hardening" keeps only #20's two tests, now step 4 |
| `docs/adr/0009-*.md` | Names the exact public route |
| `docs/architecture.md`, `docs/services/*.md` | Rule and route tables; the answer for unlisted paths |
| `docs/threat-model/` | T44 added as `Verified`, F4 renamed, changelog entry, 44 threats, "Model reflects code at" |
| `.review/best-practice-findings/` | #18 and #19 done and moved to `done/`; index and threat links |
| `docs/roadmap.md`, `README.md` | Step 2 progress, 7 of 38 findings done |

T44's scores (8 Medium, residual 6 Low) are Claude's proposal for the user to check.

## Source closed
#18 and #19 marked `Done 2026-12-30` and moved to `done/`.

## Follow-ups
Nothing new. Already tracked:
- Route manifest and cross-user test: #20, step 4
- `PUT /products/{id}` without `admin`: #16, step 4
- One error format: #7, step 6a
- Freeze rule against new `@Transactional`: `tx-99` part 1, next in step 2
