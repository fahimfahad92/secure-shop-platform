# Trivy on the four images

| | |
|---|---|
| Reference | Step 3, task 7 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `ci/image-scan`, from `main` |
| Depends on | dependency-scan |
| Related | #04 Phase 4 |
| Stage | not started |
| Created | 2027-01-01 |

## Task

- Trivy on each image built in CI, `CRITICAL,HIGH`, SARIF uploaded. Baseline as in ADR-0019.
- Real hits are expected: the images are unhardened on purpose.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
