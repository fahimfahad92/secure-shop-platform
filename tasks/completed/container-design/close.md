# Close — Design for containers

## Review

- **ADR-0017:** round 1 8/10, REVISE; round 2 9/10, ACCEPT. Defense passed.
- **ADR-0018:** 7.5/10, REVISE. Fahim accepted it with an override on 2027-01-01. The gaps are listed in its review record.

Reports: `.review/adr/0017-round1-2027-01-01.md`, `0017-round2-2027-01-01.md`, `0018-round1-2027-01-01.md`.

## Manual check

Keycloak login at `keycloak.localhost:9090` works in Chrome on macOS. Login, relay and logout through the Gateway ran from a script in containers.

## Docs updated

Listed in [`patch.md`](patch.md). Merged with PR #25.

## Source closed

Nothing to close: step 3 stays open until `step-3-close`. Both ADRs become `Accepted` there.

## Follow-ups

| What | Where |
|---|---|
| Token refresh and a real browser login through the Gateway at the new address | `containerize-services` |
| Stale images, `docker/.env`, tested jar and shipped jar, CI build time | `containerize-services` |
| Pin actions, read-only workflow permissions (T46); `.dockerignore` (T47) | `containerize-services`, risk register |
| Root in containers (T45), base image digests (T46) | Step 4, risk register |
| CI check for "local only" | Finding #28 |
