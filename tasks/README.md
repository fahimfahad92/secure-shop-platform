# Tasks

One folder per engineering task on this repo, worked through the `/task-workflow` Claude Code skill (source kept in the Interview-Preparation repo, `AI-SKILL/task-workflow/`). A task can be anything: a review finding, a bug, a feature, a refactor, an ADR. This folder keeps the record of how each task was understood, planned, built and closed; the code change lands in the rest of the repo. Moved here from `Interview-Preparation/tasks/` on 2026-12-20.

## Stages

Each stage ends at a gate: Claude stops, and the next stage starts only after approval.

| # | Stage | File | Output |
|---|---|---|---|
| 1 | Analysis | `analysis.md` | Current behaviour, reproduction, root cause, blast radius, options, recommendation, ADR needed? |
| 2 | Implementation plan | `plan.md` | Tests first, steps by file, migrations, docs to update, commits, risks, out of scope |
| 3 | Patch | `patch-proposed.diff`, then code + `patch.md` | Failing tests, then a proposed diff the user reviews before it is applied (stop), then the change in the target repo, test results, deviations from the plan |
| 4 | Verify & close | `close.md` | Diff review, manual check, docs updated, source closed, follow-ups |
| 5 | Interview drill (optional) | `drill.md` (local only, git-ignored) | One-minute answer, three interviewer questions with model answers |

`task.md` in each folder holds the reference, source, target repo and branch, and a stage log. Finished tasks move to [`completed/`](completed/README.md); their index rows stay, linking there.

## Usage

- Start: `/task-workflow <reference>`, e.g. `/task-workflow secure-shop finding #30`, `/task-workflow #1 #2 #22`, `/task-workflow https://github.com/.../issues/12`, `/task-workflow "add pagination to GET /products"`
- Continue: `/task-workflow <slug>`
- Redo a stage: `/task-workflow <slug> plan`
- Overview: `/task-workflow status`

## Index

| Task | Title | Reference | Target repo | Stage | Started | Done |
|---|---|---|---|---|---|---|
| [db-failure-generic-error-log-levels](completed/db-failure-generic-error-log-levels/task.md) | #31: generic client error on DB failures, log level tells busy from outage | secure-shop finding #31 | secure-shop-platform | done | 2026-11-14 | 2026-11-14 |
| [ci-testcontainers-docker-api](completed/ci-testcontainers-docker-api/task.md) | CI: Testcontainers 1.21.3 rejected by the runner's Docker (client API 1.32 < min 1.40) | PR #8 checks | secure-shop-platform | done | 2026-11-14 | 2026-11-14 |
| [osiv-off-hikari-config](completed/osiv-off-hikari-config/task.md) | #4 + #29: open-in-view off, explicit HikariCP config per service | secure-shop findings #4 + #29 | secure-shop-platform | done | 2026-11-14 | 2026-11-14 |
| [tx-00-adr-no-transactional](completed/tx-00-adr-no-transactional/task.md) | #30 part 0: ADR "no @Transactional" + move class-level annotations to methods | secure-shop finding #30 (part 0 of the breakdown) | secure-shop-platform | done | 2026-11-08 | 2026-11-22 |
| [tx-order-create](completed/tx-order-create/task.md) | #30: OrderService.create, CREATING first (in-flight, not business PENDING), Product call without a connection | secure-shop finding #30 + #2 + #22 | secure-shop-platform | done | 2026-11-29 | 2026-11-29 |
| [tx-order-get-all](tx-order-get-all/task.md) | #30: OrderService.getAll without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-order-get-by-id](tx-order-get-by-id/task.md) | #30: OrderService.getById without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-order-update](completed/tx-order-update/task.md) | #30 + status gap: order update (stock re-checked), confirm and cancel actions; no @Transactional | secure-shop finding #30 | secure-shop-platform | done | 2026-11-08 | 2026-11-28 |
| [tx-order-delete](tx-order-delete/task.md) | #30: OrderService.delete without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-product-create](tx-product-create/task.md) | #30: ProductService.create without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-product-get-all](tx-product-get-all/task.md) | #30: ProductService.getAll without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-product-get-by-id](tx-product-get-by-id/task.md) | #30: ProductService.getById without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-product-update](tx-product-update/task.md) | #30: ProductService.update without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-product-delete](tx-product-delete/task.md) | #30: ProductService.delete without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-profile-register](tx-profile-register/task.md) | #30: ProfileService.register, record failures as state | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-profile-get-by-sub](tx-profile-get-by-sub/task.md) | #30: ProfileService.getBySub without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-profile-update](tx-profile-update/task.md) | #30: ProfileService.update without a transaction | secure-shop finding #30 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-profile-delete](tx-profile-delete/task.md) | #30: ProfileService.delete, DELETE_PENDING / DELETE_FAILED status | secure-shop finding #30 + #1 | secure-shop-platform | not started | 2026-11-08 | |
| [tx-99-archunit-no-transactional](tx-99-archunit-no-transactional/task.md) | #30 last part: ArchUnit rule banning @Transactional | secure-shop finding #30 (last part of the breakdown) | secure-shop-platform | part 1 closed, part 2 in step 7 | 2026-11-08 | |
| [fail-closed-security-rules](completed/fail-closed-security-rules/task.md) | #18 + #19: deny unlisted endpoints, no wildcard on permissive rules | secure-shop findings #18 + #19 | secure-shop-platform | done | 2026-12-26 | 2026-12-30 |
| [container-design](completed/container-design/task.md) | Design for containers: threat model, ADR rechecks, Keycloak hostname, image build | step 3 (#04), 1/10 | secure-shop-platform | done | 2027-01-01 | 2027-01-01 |
| [port-renumber](completed/port-renumber/task.md) | New ports: Keycloak 9090, Gateway 8080, Order 8081 | step 3 (#04), 2/10 | secure-shop-platform | done | 2027-01-01 | 2027-01-01 |
| [containerize-services](completed/containerize-services/task.md) | Four Dockerfiles and the full compose stack, only Gateway and login published | step 3 (#04), 3/10 | secure-shop-platform | done | 2027-01-01 | 2027-01-01 |
| [secret-scanning](secret-scanning/task.md) | Gate policy, Gitleaks and TruffleHog in CI, pre-commit hook | step 3 (#04), 4/10 | secure-shop-platform | not started | 2027-01-01 | |
| [sast](sast/task.md) | Semgrep and SpotBugs with FindSecBugs | step 3 (#04), 5/10 | secure-shop-platform | not started | 2027-01-01 | |
| [dependency-scan](dependency-scan/task.md) | OWASP Dependency-Check and Dependabot | step 3 (#04), 6/10 | secure-shop-platform | not started | 2027-01-01 | |
| [image-scan](image-scan/task.md) | Trivy on the four images | step 3 (#04), 7/10 | secure-shop-platform | not started | 2027-01-01 | |
| [adr-threat-lint](adr-threat-lint/task.md) | CI check for the ADR log and the threat model | step 3 (#04), 8/10 | secure-shop-platform | not started | 2027-01-01 | |
| [security-code-review](security-code-review/task.md) | First security code review of all four services | step 3 (#04), 9/10 | secure-shop-platform | not started | 2027-01-01 | |
| [step-3-close](step-3-close/task.md) | Baseline of all findings, docs, closing PR | step 3 (#04), 10/10 | secure-shop-platform | not started | 2027-01-01 | |
| [full-stack-check-in-ci](full-stack-check-in-ci/task.md) | Run the full-stack check in CI | step 3 (#04), added | secure-shop-platform | not started | 2027-01-01 | |
