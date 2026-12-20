# Analysis — CI: Testcontainers 1.21.3 rejected by the runner's Docker

## Summary
The three DB services' integration tests can't start Postgres on GitHub's `ubuntu-latest` runner. The Docker client inside Testcontainers 1.21.3 uses API version 1.32, and the runner's Docker now requires at least 1.40. Testcontainers 1.21.4 fixes this on the same 1.21 line. Recommendation: set `<testcontainers.version>1.21.4</testcontainers.version>` in the three POMs. It is a test-scope patch bump, and no code changes.

## Current behaviour
- **Version:** order-, product- and user-service `pom.xml` have `spring-boot-starter-parent` 3.5.5 and `<properties>` holding only `java.version` (`pom.xml:29-31`). Boot 3.5.5 imports `testcontainers-bom` with `${testcontainers.version}` = **1.21.3** (`spring-boot-dependencies-3.5.5.pom:2398`). Resolved (`dependency:tree`, order-service): `testcontainers`, `junit-jupiter`, `postgresql`, `jdbc`, `database-commons`, all `1.21.3:test`.
- **Scope:** the Gateway doesn't use Testcontainers (no `testcontainers` in `gateway/pom.xml`), so it's unaffected.
- **CI:** `.github/workflows/build-service.yml` runs on `ubuntu-latest`. "Build and test" = `./mvnw -B -ntp verify`.
- **Results:**
  - `1ee968b` (main, 2026-11-08): all green
  - `97b7dca` (PR #8, 2026-11-14): order, product and user red; job logs end at lines 267–435, i.e. before any test output
- **Local:** Docker Desktop 28.3.2 (API 1.51, minimum 1.24) accepts 1.32, so `verify` passes locally. It also passes in a Linux `maven:3.9-eclipse-temurin-21` container against the same Docker.

## Reproduction
The CI job log quoted by Fahim: `client version 1.32 is too old. Minimum supported API version is 1.40`.

It isn't reproducible locally, because the local daemon accepts old clients. A reproduction would need a Docker 29 daemon (e.g. `docker:29-dind`) with Testcontainers pointed at it. That's not worth it: the CI run after the fix is the real check.

## Root cause
- **What changed on the runner:** GitHub's runner images moved to a newer Docker Engine. Docker Engine 29 raised the minimum accepted API version (the image lowers it to 1.40 for compatibility, as the error message shows). The `ubuntu-latest` annotation also announces the Ubuntu 26 migration from 2026-10-19. Which image ran `1ee968b` (green) is not visible without the logs. Inferred, not verified.
- **Why 1.21.3 breaks:** it still asks for API 1.32.
- **The fix:** the 1.21.4 release notes (GitHub release, 2025-12-15): "This release makes version 1.21.x works with recent Docker Engine changes". It uses the same docker-java 3.4.2 as 1.21.3, so the fix is in Testcontainers' own API-version handling. Spring Boot 3.5.16 manages 1.21.4, so overriding to it stays inside a combination Boot itself ships.

## Blast radius
- **Who is affected:** every PR touching order, product or user service is red until this is fixed. `main` is fine until its next push to those paths.
- **Change:** test scope only. Nothing in the built jars changes.
- **Local:** no effect today. It also protects local runs when Docker Desktop moves to 29.

## Options
| Option | Pros | Cons |
|---|---|---|
| **`testcontainers.version` = 1.21.4 in the 3 POMs** | Fixes the cause; one line per POM; patch release on the same line; test scope only | An override to remember to remove when the Boot parent moves to ≥ 3.5.16 |
| Boot parent 3.5.5 → 3.5.16 (brings 1.21.4) | No override | ~11 Spring patch releases in one go, beyond what this fix needs; Gateway parent drifts or must move too |
| Testcontainers 2.0.x | Current line | Major version: artifact renames (`testcontainers-postgresql`), package moves; Boot 3.5 doesn't manage it |
| Pin `runs-on: ubuntu-24.04` | One line in the workflow | May not help (24.04 images can carry the new Docker too); doesn't fix the client; pinned images retire. Fahim chose not to |
| `docker-java.properties` with `api.version=1.40` in test resources | No version change | A workaround that pins an API number by hand; breaks again when the minimum rises |

## Recommendation
Bump `testcontainers.version` to 1.21.4 in order-, product- and user-service, with a one-line comment: why, plus "remove when the parent is ≥ 3.5.16".

Verify:
1. `dependency:tree` shows 1.21.4.
2. `./mvnw -B -ntp verify` passes locally for each service.
3. PR #8's three checks go green after Fahim pushes.

What would change this: if 1.21.4 still fails on the runner, move to Boot 3.5.16 or Testcontainers 2.0.x.

## Decisions for the user
1. Add the comment line about removing the override after a Boot bump (recommended), or keep the POM change bare?
2. Track "remove the override when the parent reaches ≥ 3.5.16" as a findings-file item (#32), so it isn't only in a POM comment?

## ADR needed?
No. It's a test-dependency patch bump, easy to reverse, with no real design alternative.
