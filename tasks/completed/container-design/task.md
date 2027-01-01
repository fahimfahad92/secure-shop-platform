# Design for containers: threat model, ADR rechecks, Keycloak hostname, image build

| | |
|---|---|
| Reference | Step 3, task 1 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `docs/container-design` |
| Depends on | — |
| Related | #04 Phase 0 (design); ADR-0001, 0009, 0010, 0014; T40 |
| Stage | done |
| Created | 2027-01-01 |

## Task

Design before code, as the threat model README asks at the start of a step.

- **Threat model:** new elements and flows for containers, the compose networks, the published ports and CI; their threats in the register.
- **ADR rechecks:** 0009, 0010 and 0014 have a revisit trigger that fires when services run in containers. 0001 (Keycloak's memory) is checked in `containerize-services`.
- **ADR-0017:** Keycloak hostname and issuer when the browser and the containers reach it at different addresses.
- **ADR-0018:** how images are built: Dockerfile per service, Buildpacks or Jib.

Decided by Fahim 2027-01-01:
- The default stack publishes only the Gateway and Keycloak's login port, on `127.0.0.1`.
- Ports: Keycloak `9090`, Gateway `8080`, Order `8081`, Product `8082`, User `8083` (see `port-renumber`).

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
| analysis | 2027-01-01 | approved | All five decisions approved. Four Keycloak address designs run in containers; `localhost` as issuer does not work for the Gateway by configuration alone |
| plan | 2027-01-01 | approved | |
| patch | 2027-01-01 | approved | Applied so it can be reviewed in the files; the diff was hard to read. 17 documents. Keycloak login at `keycloak.localhost` works in Chrome (Fahim, 2027-01-01) |
| close | 2027-01-01 | approved | ADR-0017: 9/10, ACCEPT, defense passed. ADR-0018: 7.5/10, override by Fahim |
| drill | 2027-01-01 | skipped | ADR-0017 was defended in its review |
