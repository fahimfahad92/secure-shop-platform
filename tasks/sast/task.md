# Semgrep and SpotBugs with FindSecBugs

| | |
|---|---|
| Reference | Step 3, task 5 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `ci/sast`, from `main` |
| Depends on | secret-scanning |
| Related | #04 Phase 2 |
| Stage | not started |
| Created | 2027-01-01 |

## Task

- **ADR-0020, scanner choice** for SAST and SCA, with the rejected tools.
- Semgrep per service, path-filtered. Check first that each ruleset named in the requirements exists.
- SpotBugs with FindSecBugs in each Maven build.
- Results in the GitHub Security tab. Baseline as in ADR-0019.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
