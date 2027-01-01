# Issues

Bugs found by running the system, one file each. Review findings (`#N`) come from reading the code and live in [`../best-practice-findings/`](../best-practice-findings/README.md); security findings (`SEC-NNN`) in [`../security-findings/`](../security-findings/README.md).

- **File:** `BUG-NNN-<slug>.md`, numbered in order, never reused.
- **Fixed:** set `Status` to `Done <date> (<commit>)` here and in the file, then move the file to `done/`.
- **In the full-stack check:** a check that fails because of an open bug is marked with its number (`check.known_issue`), so it stays visible without failing the run. Once the bug is fixed, the check fails until the marker is removed.

| ID | Severity | Title | Service | Scheduled | Status |
|---|---|---|---|---|---|
| [BUG-001](BUG-001-gateway-500-when-refresh-fails.md) | MINOR | Gateway answers `500` instead of `401` when the token refresh fails | gateway | Later, before step 6b | Open |
| [BUG-002](BUG-002-timestamps-change-after-first-answer.md) | MINOR | An order's timestamps change after the first answer | order | Later, step 6a at the latest | Open |
