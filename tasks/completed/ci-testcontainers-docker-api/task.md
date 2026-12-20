# CI: Testcontainers 1.21.3 rejected by the runner's Docker (client API 1.32 < min 1.40)

| | |
|---|---|
| Reference | PR #8 checks failing (Fahim, 2026-11-14): "bump tc" |
| Source | https://github.com/fahimfahad92/secure-shop-platform/pull/8 checks; job log line quoted by Fahim |
| Target repo | `D:/Rnd Projects/secure-shop-platform` |
| Target branch | `review-findings` |
| Depends on | — |
| Related | PR #8; `osiv-off-hikari-config` (its commit `97b7dca` is the first CI run to hit this); `.github/workflows/build-service.yml` |
| Stage | done |
| Created | 2026-11-14 |

## Task

On PR #8 (head `97b7dca`), `build / order-service`, `build / product-service` and `build / user-service` fail in "Build and test" (`./mvnw -B -ntp verify`). The job log says: `UnixSocketClientProviderStrategy: failed with exception BadRequestException (Status 400: {"message":"client version 1.32 is too old. Minimum supported API version is 1.40, please upgrade your client to a newer version"}`.

Cause: the `ubuntu-latest` runner's Docker no longer accepts the API version (1.32) that Testcontainers 1.21.3 uses. Spring Boot 3.5.5 manages 1.21.3. Testcontainers 1.21.4 (2025-12-15) "makes version 1.21.x work with recent Docker Engine changes". Fix chosen by Fahim: bump Testcontainers via the `testcontainers.version` property, not the Boot parent, and don't pin the runner.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| analysis | 2026-11-14 | approved | `analysis.md`: one property in 3 POMs; verify locally + Linux container; CI is the real check. Decisions: POM comment yes; #32 yes |
| plan | 2026-11-14 | approved | `plan.md`: property in 3 POMs (proposed-diff stop), dependency:tree + verify, CI is the red→green check; #32 after the osiv docs commit |
| patch | 2026-11-14 | proposed diff, awaiting review | `patch-proposed.diff`: 3 POMs, +4 lines each; not applied; `git apply --check` OK; with it applied, `dependency:tree` showed all 5 Testcontainers artifacts at 1.21.4 |
| patch | 2026-11-14 | applied, green, awaiting commit approval | Diff applied unchanged; verify: order 42, product 27, user 26 green; CI pending push |
| patch | 2026-11-14 | approved | Committed `0cbbb6b`; pushed by Fahim |
| close | 2026-11-14 | approved | PR #8 green on `0cbbb6b` and `82e0c92` (was red on `97b7dca`). Manual POM review + OSV: no findings. #32 added to the findings file (committed `3958493`) |
| drill | 2026-11-14 | done | Q1–Q3 answered; verdict: pass; fix the Q2/Q3 inconsistency, lead with "smallest change that explains the failure" |
| done | 2026-11-14 | done | Moved to `tasks/completed/` |
