# Roadmap

The build order for everything after v1, and why it is in this order. The [README](../README.md#roadmap) has the short version. What each project must do is in [requirements/](requirements/README.md).

## Build sequence

Strictly sequential: each step is merged before the next starts. `#01`–`#05` are [project numbers](requirements/README.md); `finding #N` is a [review finding](../.review/best-practice-findings/README.md); `T…` is a [threat](threat-model/risk-register.md).

| Step | What | Status | Produces |
|---|---|---|---|
| 0 | #01 v1 | Done 2026-10-04 | Gateway (BFF), Order, Product and User Service, Keycloak realm as code |
| 1 | #05 threat model | Done 2026-11-08 (PR #7) | Living threat model, ADR-0001 to 0014 |
| 2 | Review findings that later steps build on | Done 2027-01-01 (PR #23) | Findings #2, #4, #18, #19, #22, #29, #31; a freeze rule against new `@Transactional` (`tx-99` part 1); [full-stack check](../e2e/README.md); ADR-0015 and ADR-0016 |
| 3 | #04 DevSecOps pipeline | In progress | All services in containers, only the Gateway port published, scanners in CI, first security code review. Finds only, doesn't fix |
| 4 | #02 container and app hardening | Planned | Security tests first, then database roles, realm, secrets, Actuator, headers, and fixes for what step 3 found |
| 5 | #03 service-to-service security | Planned | Client Credentials on Order → Product, `reserve-stock`, audience pinning |
| 6a | API contract | Planned | Findings #3, #7, #8, #33, #34, #35, #36: pagination, `ProblemDetail`, optimistic locking, correlation ID, idempotency key. Before any UI code |
| 6b | #01 v2 frontend | Planned | Next.js app through the Gateway only, plus the carried-over list in #01 |
| 6c | #01 v2 resilience and observability | Planned | Tracing, metrics, timeouts, circuit breaker (findings #37, #38), refresh token rotation |
| 6d | #01 v2 API hardening | Planned | Rate limits, session cap, audit log |
| 6e | Payment-driven order status | Planned | Payment confirms an order, not its owner (ADR-0016's revisit trigger, rest of T15) |
| 7 | Cleanup | Planned | Findings #1, #9, #10, #11, #12, #13, #25, #27, #28, the other `tx-*` tasks and the full `@Transactional` ban (closes #30), plus tech debt from steps 3–6 |
| 8 | Spring Boot 4 and Java 25 | Planned | Upgrade on a tested base; finding #32 |
| 9 | AWS deployment | Planned | See [Step 9](#step-9-aws-deployment) |

There are no fixed dates. The first target is a secure backend: steps 2 to 6a.

## Why this order

- **Threat model first.** It is cheap and its ranked list tells every later step what matters most. Every threat has a step that fixes it or an ADR that accepts it.
- **Review findings next,** but only those later steps build on. Fail-closed security rules have to exist before steps 5 and 6 add endpoints.
- **Pipeline before hardening.** Step 3 builds plain containers on purpose, so the scans report real problems and step 4 has a baseline to improve.
- **Hardening starts with tests.** Step 4 changes the realm, secrets and Gateway config. Tests for those protections come first, so a hardening change can't break one silently.
- **Service-to-service auth after hardening,** on a base that is already scanned.
- **API contract before the frontend,** so the UI is built once against the final shapes.
- **Resilience after step 5,** because step 5 rewrites the Order → Product call.
- **AWS last,** once nothing depends on "it only runs on one laptop".

## Where security issues are fixed

| Step | Threats and findings |
|---|---|
| 2 | T44 (findings #18, #19) |
| 3 | T40, first half of T35; first security code review |
| 4 | T2, T7, T9, T17, T23, T25, T26, T27, T28, T31, T32, T34, T35, T42, T43; findings #5, #6, #15, #16, #17, #20, #21, #23, #24, #26; serious results from step 3 |
| 5 | T16, spoofing half of T38 |
| 6a | Pagination half of T12; finding #36 |
| 6b–6d | T5, T6, rate-limit half of T12, T19, T20, T29, T36, T41; carried-over part of T4 |
| 7 | T21 (finding #1) |
| 9 | Accepted for local use only: T1, T30, T33, T37, T39, rest of T38 |

Rules:

- Every security fix comes with a test that proves it, and its row in the [risk register](threat-model/risk-register.md) is updated in the same PR.
- A step can't close while a threat assigned to it is still open, unless it moves to another step with a reason.
- Serious new security findings are fixed in the current step. Other new findings go to step 7.
- Phases marked "stretch" in the requirements are skipped unless chosen on purpose.

## Step 9: AWS deployment

Added as a build step 2026-12-26; until then it was a deferred list. ADR-0001, 0002, 0012, 0013 and 0014 are scoped to local use and all reopen at the first deployment outside a developer machine.

1. **Second security review** of the whole system, before anything is deployed.
2. **Production ADRs,** one or a small set, covering:

| Decision | From | Notes |
|---|---|---|
| Identity provider: self-hosted Keycloak on ECS, or a hosted one | ADR-0001, ADR-0012 (T30) | Keycloak would need production mode, its own database, more than one instance and an owner for patching |
| Gateway session store (Spring Session with JDBC or Redis) and more than one Gateway instance | ADR-0002 | Today sessions are in memory and a restart logs everyone out. Tokens are stored in the session, so they move with it |
| Tokens at rest in the session store | ADR-0002 | Every user's refresh token sits there. Decide network isolation, dedicated credentials, encryption key outside the store (KMS), short session TTL, refresh rotation (T29), and a kill switch. Compare against a stateless BFF |
| TLS: where it ends, and how internal traffic is protected | ADR-0014 (T1, T37, T38, T39) | `Secure` cookies and HSTS depend on it |
| Personal data encryption at rest | ADR-0013 (T33) | |

3. **Infrastructure as code:** Terraform for the network, load balancer, image registry, ECS services and database.
4. **Local rehearsal:** run the deployment against [Floci](https://github.com/floci-io/floci), a local AWS emulator, and the GitHub Actions workflow with [`act`](https://github.com/nektos/act). IAM is not tested locally. GitHub OIDC, security groups and real timing can only be checked on AWS.
5. **Deploy to AWS** with a budget alarm.

## Expected ADRs for the review findings

Steps 2, 4, 6a and 7 work from the findings, not from a requirements file, so their expected decisions are listed here.

| Finding | Step | ADR |
|---|---|---|
| #30 (replaces #2's) | 2, 7 | Done: [ADR-0015](adr/0015-no-transactional-failures-recorded-as-state.md), no `@Transactional` |
| #6 | 4 | Per-service Postgres roles: schema plus roles vs database per service; which rights each role gets |
| #3 | 6a | Pagination contract: offset vs cursor, page-size cap, response shape |
| #7 | 6a | Error format: RFC 9457 `ProblemDetail` everywhere, and how custom exceptions map. Can include #8 if `ETag` / `If-Match` becomes part of the contract |
| #13 | 7 | Shared code: accept duplication vs a small shared library |

The other findings are bug fixes, config, cleanups or missing tests. Those that came from an ADR review update that ADR's Verification section instead. Finding #28 may need an ADR that supersedes ADR-0014 if its fix changes the decision.

## Changes to this plan

- **2027-01-01:** step 2 closed. The full-stack check found [BUG-001](../.review/issues/BUG-001-gateway-500-when-refresh-fails.md) (Gateway answers `500` when a token refresh fails). It is not critical and has no step yet, but has to be fixed before step 6b.
- **2026-12-26:** plan moved here from a private planning repo. AWS deployment became step 9. Findings #15, #16, #17, #20, #21, #23, #24 and #26 moved from step 7 to step 4. TLS moved from step 4 to step 9, following ADR-0014. Security code reviews added to steps 3 and 9.
- **2026-11-29:** step 2 cut down to what later steps build on; #5 and #6 moved to step 4, API contract items to the new step 6a, the rest to step 7. Steps 7 and 8 added.
- **2026-10-10:** order changed to #05, review findings, #04, #02, #03, then #01 v2.
