# OWASP Dependency-Check and Dependabot

| | |
|---|---|
| Reference | Step 3, task 6 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `ci/dependency-scan`, from `main` |
| Depends on | sast |
| Related | #04 Phase 3; finding #14 |
| Stage | not started |
| Created | 2027-01-01 |

## Task

- OWASP Dependency-Check for the four Maven modules, threshold CVSS 7, baseline as in ADR-0019.
- Dependabot for Maven, GitHub Actions and Docker.
- Needs a free NVD API key as a GitHub secret. Fahim creates it.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
