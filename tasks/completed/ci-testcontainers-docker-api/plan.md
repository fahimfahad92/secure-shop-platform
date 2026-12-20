# Plan — CI: Testcontainers 1.21.3 rejected by the runner's Docker

## Approach
Override `testcontainers.version` to `1.21.4` in order-, product- and user-service, with a POM comment (decision 1: yes). Track the override's removal as findings-file item #32 (decision 2: yes). Both recommendations were taken; Fahim approved on 2026-11-14. Target: `secure-shop-platform`, branch `review-findings`.

## Steps
1. **Test first (none that can fail locally).** The local Docker accepts API 1.32, so no local test is red today. The failing check is CI itself: PR #8's `build / order-service`, `build / product-service` and `build / user-service` jobs. Recorded as a deviation from "write the failing test first", with this reason.
2. **`backend/{order,product,user}-service/pom.xml`.** In `<properties>`, after `java.version`:
   ```xml
   <!-- Boot 3.5.5 manages Testcontainers 1.21.3, whose Docker client (API 1.32) the CI runner's
        Docker rejects (minimum 1.40). 1.21.4 fixes it. Remove once the parent is >= 3.5.16
        (finding #32). -->
   <testcontainers.version>1.21.4</testcontainers.version>
   ```
   This goes through the proposed-patch review stop (skill stage 3, step 3).
3. **Check the version:** `./mvnw -B -ntp dependency:tree -Dincludes=org.testcontainers` in each service shows only `1.21.4`.
4. **Full suite:** `./mvnw -B -ntp verify` in each service, green. Spotless doesn't format the POMs (check that it still passes).
5. **CI:** after Fahim pushes, PR #8's three checks pass. If the build still fails with the same error, stop and go back to analysis (fallback: Boot 3.5.16 or Testcontainers 2.0.x).

## Migrations / config
None. No workflow change (no runner pin, Fahim's decision).

## Docs to update
`.review/best-practice-findings/README.md`:
- **New #32**, MINOR, rule GEN-DEP: "Testcontainers version override in 3 POMs; remove when the Boot parent is ≥ 3.5.16". Table row (`Open`) and section with where, what, why, and the fix direction.
- **The fix itself:** recorded in the PR #8 description draft (the CI line).

No threat model, ADR or `docs/` change: the build and the runtime behaviour don't change.

## Commits
In `secure-shop-platform`, on `review-findings`:
1. `build(test): bump Testcontainers to 1.21.4 for newer Docker on CI` — the 3 POMs
2. With the docs: #32 goes into `.review/best-practice-findings/README.md`.

The findings file already has the uncommitted `osiv-off-hikari-config` stage 4 edits. Order: commit that task's docs first (still waiting on Fahim's approval), then add #32 in this task's commit 2, so each commit holds only its own task's changes.

## Risks and rollback
| Risk | Mitigation |
|---|---|
| 1.21.4 still fails on the runner (a different minimum) | Step 5 stops; fallback in the analysis |
| 1.21.4 changes a test behaviour | Local `verify` on all 3 services before commit |
| The override outlives the Boot bump and pins an old version | #32 + the POM comment |

Rollback: revert the commit.

## Out of scope
- The Boot parent bump (all services, Gateway too)
- Testcontainers 2.x
- Runner pinning
- The Node 20 / `setup-java@v4` deprecation warnings in the same CI run (annotations only, not failures). Noted under step 3 (#04 pipeline) if wanted
