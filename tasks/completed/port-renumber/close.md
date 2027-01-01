# Close — New ports and Keycloak name

## Review

Code and config reviewed by Fahim as a diff, docs in the files. No separate review skill was run: apart from `e2e/`, the change is addresses only.

## Manual check

Chrome login through the Gateway at the new addresses (Fahim, 2027-01-01).

## Docs updated

Listed in [`patch.md`](patch.md). T27 and T42 have a new control (Keycloak bound to `127.0.0.1`) and stay `Open`.

## Source closed

Nothing to close: step 3 stays open until `step-3-close`.

## Follow-ups

| What | Where |
|---|---|
| Postgres and the services off the network; refresh and browser login with the services in containers | `containerize-services` |
| Health port `8090` | Step 4, #02 Phase 2 |
| Moving an older realm is documented but not tested | `docs/keycloak-setup.md`; to be tried on the first computer that has one |
