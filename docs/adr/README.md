# Architecture Decision Records

Why the system is built the way it is. One file per decision, numbered once for the whole repo: `NNNN-short-title.md`. Security decisions carry `Category: security`; there is no separate series.

Pass mark: 8/10 (raised from 7 on 2026-11-08: the last 5 Accepted ADRs, 0010–0014, average 8.7)
Target: 8/10

## Index

| # | Title | Category | Impact | Status | Score | Step |
|---|---|---|---|---|---|---|
| [0001](0001-keycloak-as-the-only-authorization-server.md) | Keycloak as the only Authorization Server | security | high | Accepted | 8 | 1 (#05) |
| [0002](0002-bff-tokens-stay-in-the-gateway.md) | BFF: tokens stay in the Gateway, the browser holds only a session cookie | security | high | Accepted | 9 | 1 (#05) |
| [0003](0003-gateway-checks-session-services-enforce-rules.md) | The Gateway checks only "is there a session"; services enforce the rules | security | high | Accepted | 8.5 | 1 (#05) |
| [0004](0004-owner-from-token-sub-404-for-others.md) | Owner from the token's `sub`, `404` for other users' data | security | normal | Accepted | 9.5 | 1 (#05) |
| [0005](0005-price-from-the-catalog-never-from-the-client.md) | Price from the catalog, never from the client | security | normal | Accepted | 10 | 1 (#05) |
| [0006](0006-realm-as-code-secrets-as-placeholders.md) | Realm as code, secrets as `${...}` placeholders | security | normal | Accepted | 9 | 1 (#05) |
| [0007](0007-fail-at-startup-on-a-missing-secret.md) | Fail at startup on a missing secret | security | normal | Accepted | 9.5 | 1 (#05) |
| [0008](0008-schema-per-service-on-one-postgres.md) | Schema per service on one Postgres instance | architecture | normal | Accepted | 9.5 | 1 (#05) |
| [0009](0009-order-to-product-unauthenticated-in-v1.md) | Order → Product call unauthenticated in v1 | security | high | Accepted | 8 | 1 (#05) |
| [0010](0010-dev-login-password-grant-behind-a-flag.md) | Dev login: password grant behind a property and the `dev` profile | security | normal | Accepted | 8.5 | 1 (#05) |
| [0011](0011-realm-roles-and-per-service-audience.md) | Realm roles for `user`/`admin`, an audience per service | security | high | Accepted | 8.5 | 1 (#05) |
| [0012](0012-accept-single-keycloak-instance.md) | Accepted risk: single Keycloak instance (T30) | security | normal | Accepted | 8.5 | 1 (#05) |
| [0013](0013-accept-unencrypted-pii-at-rest.md) | Accepted risk: profile PII unencrypted at rest (T33) | security | normal | Accepted | 9.5 | 1 (#05) |
| [0014](0014-accept-no-tls-local-rnd.md) | Accepted risk: no TLS on any flow, local R&D only (T1, T37, T38, T39) | security | high | Accepted (override) | 8.5 | 1 (#05) |
| [0015](0015-no-transactional-failures-recorded-as-state.md) | No `@Transactional`; failures recorded as state | architecture | high | Accepted | 9 | 2 (review findings) |
| [0016](0016-order-status-changes-only-through-actions.md) | Order status changes only through actions; transitions are conditional updates | architecture | normal | Accepted | 8 | 2 (review findings) |
| [0017](0017-one-keycloak-address-for-browser-and-containers.md) | One Keycloak address for browser and containers: `keycloak.localhost:9090` | architecture | high | Proposed | 9 | 3 (#04) |
| [0018](0018-multi-stage-dockerfile-per-service.md) | One multi-stage Dockerfile per service | architecture | normal | Proposed (override) | 7.5 | 3 (#04) |

0001 to 0011 are retroactive: they record decisions #01 v1 already made. 0012 to 0014 accept risks from the [threat model](../threat-model/risk-register.md).

## When to write one

One ADR per **decision**, not per phase. Write one when the choice is hard to reverse, had real alternatives, or will be questioned later ("why not X?"). A rejected option counts too, such as "no database read replicas". Config tweaks, cleanups and added tests don't need one.

- Each step lists its expected decisions, in its [requirements](../requirements/README.md) or in the [roadmap](../roadmap.md#expected-adrs-for-the-review-findings). A step is done when every one has an ADR, or is struck with a one-line reason.
- When a threat drove the decision, link its risk register ID.

**Old step numbers.** Some accepted ADRs (0003, 0004, 0007, 0008, 0011, 0013) say "step 2" for work that has moved since. Their text stays as accepted, except 0003, which was updated when findings #18 and #19 were fixed (see the note at its end). Today: per-service database roles (finding #6), ownership guards (#20, #21) and the token issuer test (#17) are in step 4, and shared code (#13) is in step 7.

## Format

[MADR](https://adr.github.io/madr/) with a few additions. Every ADR has:

- A header table: `Status`, `Date`, `Category`, `Impact`, `Deciders`, `Step`, `Drivers` (risk IDs, findings, requirements), `Supersedes`, `Superseded by`. On an override: `Accepted with override: <score>/10, <date>, reason: <reason>`
- Context and problem statement, decision drivers, considered options (table with pros and cons, including the rejected option people will ask about)
- Decision outcome, then a **one-minute answer**: the decision, the main reason and the main cost, in about three sentences
- Consequences, with the negatives stated as residual risk
- How the decision is verified (code or test names)
- A migration path, a revisit trigger, and for security ADRs a review date
- A review record at the bottom

`Impact: high` means the decision crosses services or sets a security boundary.

## Status

`Proposed` while its step is open, `Accepted` when the step's PR merges, `Superseded by NNNN` when a later step changes it. An Accepted ADR's decision is never edited in place: write a new ADR that supersedes it.

## Review

The reviewer is the `architecture-kata-reviewer` skill in ADR mode; the approver is Fahim.

**Before grading**

- Draft on the step's branch with status `Proposed`. Claude may draft; Fahim reviews and rewrites before grading.
- Self-check: two or more real options, honest negatives, a revisit trigger, how it is verified, drivers linked.
- Grade a step's ADRs together before its PR, so contradictions between them show up.

**Grading**

1. Grade: `/architecture-kata-reviewer adr docs/adr/<file>`, or the folder for a whole step. Run it in a fresh session if Claude helped draft the ADR in the current one.
2. Score /10 over five dimensions (context and drivers, options, decision and rationale, consequences and risk, accuracy and verifiability), 0–2 each. Hard gates cap the score at 6: fewer than two real options, no stated costs, a wrong fact about the code that affects the decision, a contradiction with an Accepted ADR without `Supersedes`, or no clear decision. Claims are checked against the code.
3. Score at or above the pass mark: ACCEPT. Between the pass mark and the target: ACCEPT (below target), with the changes that would reach the target. Below the pass mark: REVISE, then re-grade.
4. `Impact: high` needs a passed defense too: Fahim answers the reviewer's objection in drill mode before the ADR is accepted.
5. Only Fahim can accept below the pass mark, recorded as an override.
6. The reviewer's table goes into the ADR's review record; the final score goes into the index above.

**Accepting.** `Proposed` becomes `Accepted` in the step's PR. A step can't merge with a `Proposed` ADR on its list. At the start of each step, list the ADRs whose revisit trigger or review date has fired, and supersede or reconfirm them first.

**Lint.** Step 3 adds a CI check for this log and the risk register (see [requirements](../requirements/04-devsecops-pipeline.md)).

Raising the bar: the pass mark goes to 8 once the last 5 Accepted ADRs average 8 or more, and to 9 once 10 or more Accepted ADRs average 9 or more.

The rubric was calibrated on 2026-10-10 against three sample ADRs. It scored about two points stricter than a gut score, mostly for missing verification and hidden costs, and was kept that way.
