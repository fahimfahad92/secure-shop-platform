# Close — CI: Testcontainers 1.21.3 rejected by the runner's Docker

## Review
The diff (`0cbbb6b`) is POM-only, so the Java review skills (`java-scoped-code-review`, `spring-api-security-review`) don't fit it. I reviewed it by hand:

| Check | Result |
|---|---|
| Property placement | `<testcontainers.version>` in `<properties>` of each service POM, the property the Boot BOM import reads (`spring-boot-dependencies-3.5.5.pom:2398`) |
| Coverage | `dependency:tree` showed all 5 Testcontainers artifacts at `1.21.4:test` (patch stage) |
| Scope | Test only; nothing in the built jars changes |
| Known vulnerabilities | OSV query for `org.testcontainers:testcontainers`, `postgresql` and `junit-jupiter` 1.21.4: none (2026-11-14) |
| Gateway | Doesn't use Testcontainers, so unchanged on purpose |

No findings.

## Manual check
The real check is CI on PR #8 after Fahim's push:

| Commit | build / order-service | build / product-service | build / user-service |
|---|---|---|---|
| `97b7dca` (before) | failure | failure | failure |
| `0cbbb6b` (this fix) | success | success | success |
| `82e0c92` (next commit, #31) | success | success | success |

Before the push, the cause was confirmed from the failing job log Fahim pasted: `client version 1.32 is too old. Minimum supported API version is 1.40`. No local run was needed, because the local Docker accepts the old client.

## Docs updated
- **`.review/best-practice-findings/README.md`:** **#32 added**, with a table row (`Open`) and a section saying where, what, why and the fix direction. Not committed yet.
- **POM comments:** they already point to #32.
- **No `docs/` or threat-model change:** the build and runtime behaviour are unchanged.

## Commit
`3958493` — docs: track the Testcontainers override as finding #32. Not pushed.

## Source closed
The source was PR #8's failing checks. They are green since `0cbbb6b`. There's no finding to close: the fix created #32 instead.

## Follow-ups
- **#32:** remove the override when the Boot parent is ≥ 3.5.16 (findings file).
- **CI deprecation notices** (not failures), outside this task:
  - Node 20 actions forced onto Node 24
  - `actions/setup-java@v4` deprecated
  - the `ubuntu-latest` → Ubuntu 26 migration

  They belong to the #04 pipeline project (step 3). Not tracked yet; say if you want them in the findings file.
