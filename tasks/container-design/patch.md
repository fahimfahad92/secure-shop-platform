# Patch — Design for containers

## What changed

| File | Change |
|---|---|
| `docs/adr/0017-*.md`, `0018-*.md`, `docs/adr/README.md` | Two new ADRs, `Proposed` |
| `docs/adr/0009-*.md`, `0010-*.md`, `0014-*.md` | Reconfirmed for containers; decisions unchanged |
| `docs/threat-model/` | Planned container design, CI and images in scope, T45 to T47 |
| `docs/requirements/04-devsecops-pipeline.md` | Phase 0 names the decided ports, networks and Keycloak address |
| `docs/development.md` | Full-stack check also after a Java version or base image change |
| `.review/` | Progress on finding #28; two review reports for ADR-0017 |

## Tests

No code. Checked with a script: every threat has one register row, scores add up, every ADR is in the index, no broken links.

## Proposed patch review

Applied 2027-01-01 without a commit, because the diff was hard to read, and reviewed in the files. Approved the same day.

## Deviations from the plan

ADR-0017 changed after its first review (8/10, REVISE): the override inside containers, the `curl` limit and `keycloak.test` as the fallback. Round 2: 9/10, ACCEPT. So the committed files differ from `patch-proposed.diff`.

## Open

ADR-0018 is not graded yet. It has to be before `containerize-services` starts.
