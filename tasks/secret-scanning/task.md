# Gate policy, Gitleaks and TruffleHog in CI, pre-commit hook

| | |
|---|---|
| Reference | Step 3, task 4 of 10 |
| Source | [`docs/requirements/04-devsecops-pipeline.md`](../../docs/requirements/04-devsecops-pipeline.md) |
| Target repo | secure-shop-platform |
| Target branch | `ci/secret-scanning`, from `main` |
| Depends on | containerize-services |
| Related | #04 Phase 1; T35 (first half); ADR-0006 (custom rule) |
| Stage | not started |
| Created | 2027-01-01 |

## Task

- **ADR-0019, gate policy:** what fails a build, how suppressions are recorded, who approves them, how long they last.
- Gitleaks and TruffleHog in CI, and a local pre-commit hook.
- ADR-0006 asks for a custom rule over the realm's `credentials` values that allows only the two seeded users.

Decided by Fahim 2027-01-01: a found secret always fails. For the other scanners, existing findings go into a recorded baseline that expires in step 4, and only new ones fail.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2027-01-01 | created | Part of the step 3 breakdown |
