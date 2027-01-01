# Plan — New ports and Keycloak name

Keycloak `keycloak.localhost:9090`, Gateway `8080`, Order `8081`. Product `8082` and User `8083` stay. Branch: `chore/port-renumber`.

## Steps

1. **Check first:** switch `e2e/stack.py` to the new addresses and run the full-stack check. It must fail, because the services still use the old ones.
2. **Name check:** `e2e/setup.py` tests that `keycloak.localhost` resolves, and prints the hosts-file line to add if it doesn't.
3. **Keycloak:** `docker-compose.yml` publishes `127.0.0.1:9090:9090` and sets `KC_HTTP_PORT` and `KC_HOSTNAME`.
4. **Realm:** the Gateway client's five addresses move from `8090` to `8080`.
5. **Services:** new Keycloak address in all four, new Order address in the Gateway, `server.port=8080` for the Gateway, and a new `server.port=8081` line for Order, which has none today.
6. **Small code edits:** one comment in `AuthController` and one address in `KeycloakAdminPropertiesTest`. No production logic changes.
7. **Postman:** collection variables, one description and the three curl files.
8. **Docs:** README, architecture, development, Keycloak setup and the four service docs.
9. **Existing Keycloak data:** `keycloak-setup.md` explains both ways to update it: edit the client (keeps users) or re-import (deletes registered users).
10. **Threat model:** new ports in `system.md`, Keycloak's local-only port noted on T27 and T42, one changelog entry. No scores change.
11. **Old design documents:** one line at the top of each, pointing to the current ports.
12. **Step 4 plan:** health port changes from `8081` to `8090`.

## How we know it works

- All tests and the format check pass in the four services.
- The full-stack check passes, with BUG-001 as the only known issue. It includes login, logout and token refresh at the new address.
- Keycloak's port answers on `127.0.0.1` and not on the Mac's network address.
- A final search finds no old port without a reason.
- You log in once through the Gateway in Chrome.

## Review and commits

- You see the code and config as a diff before I apply it. Docs go straight into the files, uncommitted, with a reading list.
- Three commits: full-stack check with config and realm, Postman and docs, task files. Then one PR, after you approve.

## Risks

- A missed line reaches the wrong service and shows up as a `401`. The full-stack check and the final search cover this.
- Other laptops need the new realm addresses and a fresh Postman import.
- Undo: revert the PR. A realm already updated by hand has to be changed back by hand.

## Not in this task

Containers for the services, closing Postgres's port (both task 3), and fixing BUG-001.
