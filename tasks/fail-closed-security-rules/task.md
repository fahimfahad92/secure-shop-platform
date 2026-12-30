# Fail-closed security rules: deny unlisted endpoints, no wildcard on permissive rules

| | |
|---|---|
| Reference | secure-shop findings #18 + #19 |
| Source | `.review/best-practice-findings/018-*.md`, `.review/best-practice-findings/019-*.md` |
| Target repo | secure-shop-platform |
| Target branch | `fix/fail-closed-security-rules` |
| Related | ADR-0003 (Scheduled hardening items 1, 2, 5), ADR-0004, ADR-0016, #20 (route manifest, step 4), T9, T13 |
| Stage | drill |
| Created | 2026-12-26 |

## Task

- **#18:** in User and Order Service, `anyRequest()` lets every logged-in user reach an endpoint that has no rule of its own. List each endpoint, then `denyAll()`. Add `deleteMyProfile_noToken_returns401` and a test per service that an unmapped path is refused.
- **#19:** `GET /products/**` (Product Service, Gateway rules and Gateway route) is public and `GET /orders/**` needs only read scope + `user`, so a new `GET` under either is open on day one. Replace the wildcards with exact routes, in the services and the Gateway together.

Both land before steps 5 and 6 add endpoints.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| analysis | 2026-12-26 | approved 2026-12-30 | `analysis.md`: the findings' suggested fix is not enough; `/orders/{id}` also matches `/orders/all`, and `denyAll()` hides real errors. all 4 recommendations accepted |
| plan | 2026-12-30 | approved 2026-12-30 | `plan.md`: tests first, then 4 modules, 5 commits, one PR. New threat row T44 accepted |
| patch | 2026-12-30 | approved 2026-12-30 | `patch-proposed.diff`: 5 files, applied 2026-12-30. New tests fail today for the expected reasons (11 failures); with the diff all 4 suites pass. Order also hides real errors today: a read-only token gets `403` instead of `500` |
| close | 2026-12-30 | approved 2026-12-30 | `close.md`: docs updated, #18 and #19 closed, T44 added. Full-stack manual check skipped by the user |
| drill | 2026-12-30 | in progress | |
