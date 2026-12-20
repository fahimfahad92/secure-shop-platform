# Patch — CI: Testcontainers 1.21.3 rejected by the runner's Docker

Target: `secure-shop-platform`, branch `review-findings`.

## What changed
| File | Change |
|---|---|
| `backend/{order,product,user}-service/pom.xml` | `<testcontainers.version>1.21.4</testcontainers.version>` in `<properties>`, with a comment: why, and to remove it once the parent is ≥ 3.5.16 (#32) |

## Tests
- **Red:** no local red run is possible, because the local Docker 28.3.2 accepts API 1.32. The red check is PR #8's CI on `97b7dca`: `client version 1.32 is too old. Minimum supported API version is 1.40`.
- **`dependency:tree -Dincludes=org.testcontainers`** (order-service, diff applied): `testcontainers`, `junit-jupiter`, `postgresql`, `jdbc` and `database-commons` all resolve to `1.21.4:test`.
- **`./mvnw -B -ntp verify`:**

  | Service | Tests | Result |
  |---|---|---|
  | order-service | 42, 0 failures, 0 errors | BUILD SUCCESS |
  | product-service | 27, 0 failures, 0 errors | BUILD SUCCESS |
  | user-service | 26, 0 failures, 0 errors | BUILD SUCCESS |

  The test counts are the same as before the bump.
- **Cleanup:** the test containers were reaped. The only `java.exe` left is IntelliJ's Maven server (parent `idea64`), not from this run.
- **Pending:** the CI run on PR #8 after Fahim pushes. That is the real red → green check.

## Proposed patch review
`patch-proposed.diff` (3 files, +12) was approved by Fahim on 2026-11-14 with no changes and applied with `git apply`. The applied diff is byte-identical to the reviewed one.

## Deviations from the plan
None. "No failing local test" was already planned.

## Commits
`0cbbb6b` — build(test): bump Testcontainers to 1.21.4 for newer Docker on CI (3 POMs, +12). Not pushed.
