# New ports: Keycloak 9090, Gateway 8080, Order 8081

| | |
|---|---|
| Reference | Step 3, task 2 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `chore/port-renumber`, from `main` |
| Depends on | container-design |
| Related | ADR-0017 |
| Stage | done |
| Created | 2027-01-01 |

## Task

Decided by Fahim 2027-01-01. Done on the current setup, before containers, so that a failure has one cause.

| | Today | New |
|---|---|---|
| Keycloak | 8081 | 9090 |
| Gateway | 8090 | 8080 |
| Order | 8080 | 8081 |
| Product | 8082 | 8082 |
| User | 8083 | 8083 |

Today's ports appear in 29 files outside `tasks/` (counted 2027-01-01).

Covers service config, the realm's redirect URIs, tests, Postman, curl files, docs and `e2e/`. Accepted ADRs and dated review records keep their text. An existing local `keycloak-data/` keeps the old redirect URIs, so the docs have to say what to do with it.

Keycloak's host name changes in the same edit, from `localhost` to `keycloak.localhost` (ADR-0017), because the same lines change. ADR-0017 has to be graded first.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
| analysis | 2027-01-01 | approved | All three decisions approved |
| plan | 2027-01-01 | approved | |
| patch | 2027-01-01 | approved | Code and config approved. Docs and Postman updated, waiting for review. 211 service tests, the full-stack check and a Chrome login through the Gateway pass |
| close | 2027-01-01 | approved | |
| drill | 2027-01-01 | skipped | Mostly address changes |
