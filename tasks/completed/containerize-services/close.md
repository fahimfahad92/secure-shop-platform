# Close — Services in containers

## Review

Code and config reviewed by Fahim. No separate review skill was run. The images get their first scan in `image-scan`, and the code its review in `security-code-review`.

## Manual check

Fahim, 2027-01-01, default setup in Chrome: login through the Gateway works, and Order Service on `8081` can't be opened.

## Docs updated

Listed in [`patch.md`](patch.md). T40 is `Verified`.

## Source closed

#04 Phase 0 is done. Step 3 stays open until `step-3-close`.

## Follow-ups

| What | Where |
|---|---|
| Full-stack check in CI | `full-stack-check-in-ci` |
| Timestamps change after the first answer | BUG-002, step 6a at the latest |
| Root user, smaller base image, digests, real health endpoints, jar layers | Step 4, #02 Phases 1 and 2 |
| Updates for the pinned actions | `dependency-scan` |
