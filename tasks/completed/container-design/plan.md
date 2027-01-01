# Plan — Design for containers

## Approach

Documents only. Write the two ADRs and the threat model for the approved design, and reconfirm the three ADRs whose trigger fired. The model describes the planned state where it is not built yet, and says so: `containerize-services` turns "planned" into "today".

## Steps

1. **ADR-0017, Keycloak address:** `docs/adr/0017-one-keycloak-address-for-browser-and-containers.md`, `Proposed`, category architecture, impact high (crosses all services). Options and results come from the analysis: one shared name; `localhost` with addresses set by hand; `localhost` with Gateway code; `host.docker.internal`. States what was not tried: a real browser, Windows, Linux.
2. **ADR-0018, image build:** `docs/adr/0018-multi-stage-dockerfile-per-service.md`, `Proposed`, category architecture, impact normal. Options: multi-stage Dockerfile, Dockerfile that copies a jar, Buildpacks, Jib.
3. **ADR index:** two rows in `docs/adr/README.md`.
4. **Reconfirm 0009, 0010, 0014:** one dated "reconfirmed" row in each review record, with the reason. In 0014, a note under Verification that container URLs will use service names. No decision text changes.
5. **`docs/threat-model/system.md`:** the two networks, which ports are published and where, the image build and CI as elements, the flows between them, and the new trust boundaries. Takes the next free `E`, `F` and `TB` numbers.
6. **STRIDE files:** a new `stride/containers-and-ci.md` with T45 (root in the container), T46 (action or base image replaced under the same tag) and T47 (secret in an image layer). Planned controls noted on T40, T27, T32 and T42.
7. **`risk-register.md`:** rows for T45 to T47 with scores and steps. T40 `In progress` with its branch once `containerize-services` starts, not now.
8. **`docs/threat-model/README.md` and `changelog.md`:** CI/CD and images move from "out of scope" into scope; the new STRIDE file is listed; one changelog entry.
9. **Finding #28:** a note that `127.0.0.1` bindings cover its first item once containers land. It stays open.
10. **Requirements #04, Phase 0:** replace the old example addresses with the decided ones, linking ADR-0017.

## Checks

- Every `T` in the STRIDE files has one register row and the other way round; every ADR file has an index row; no broken links. A throwaway script now, the real lint in `adr-threat-lint`.
- Statements about current code checked against the code again.
- Try the login page at `keycloak.localhost` in a real browser before ADR-0017 is accepted. This needs Fahim: open one link and say whether the page loads.

## Migrations / config

None. Ports change in `port-renumber`, containers in `containerize-services`.

## ADR review

The convention wants a graded review in a fresh session, because Claude drafts these. Both ADRs stay `Proposed` until then, and are accepted in the step's closing PR at the latest. ADR-0017 is impact high, so it also needs Fahim to defend it.

## Commits

1. `docs(tasks): analyse and plan the container design`
2. `docs(adr): add 0017 Keycloak address and 0018 image build`
3. `docs(adr): reconfirm 0009, 0010 and 0014 for containers`
4. `docs(threat-model): model containers, networks and CI`

## Risks and rollback

- The model could describe something that is then built differently. `containerize-services` has to update it in the same PR.
- Rollback: revert the PR. Nothing runs from these files.

## Out of scope

- Fixing T45: step 4 (#02).
- Pinning actions and read-only workflow permissions (T46): built in `containerize-services`, which changes the workflows anyway.
- `.dockerignore` (T47): `containerize-services`.
