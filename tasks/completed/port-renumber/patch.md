# Patch — New ports and Keycloak name

## What changed

| File | Change |
|---|---|
| `application.properties` of all four services | New Keycloak address; Gateway `8080`; Order's address; new `server.port=8081` in Order |
| `docker/docker-compose.yml` | Keycloak on `127.0.0.1:9090`, fixed address `keycloak.localhost` |
| `docker/keycloak/secure-shop-realm.json` | The Gateway client's five addresses |
| `AuthController.java`, `KeycloakAdminPropertiesTest.java` | One comment, one test value |
| `e2e/stack.py`, `e2e/setup.py` | New addresses; a check that `keycloak.localhost` leads to this computer |
| `postman/`, `docs/`, `README.md` | New addresses, moving an older realm, threat model, step 4 health port |

## Tests

- New full-stack check against the old config: fails, Keycloak doesn't answer at the new address.
- `./mvnw -B -ntp spotless:check verify`: Gateway 29, Order 109, Product 36, User 37, no failures.
- `python3 e2e/run.py`: 147 passed, 0 failed, BUG-001 known.
- Keycloak's port is open on `127.0.0.1` and closed on the network address.
- Chrome login through the Gateway (Fahim).

Not tested: moving an older realm, the Postman collection, Windows, Linux.

## Proposed patch review

Code and config approved 2027-01-01 from `patch-proposed.diff`. Docs reviewed in the files.

## Deviations from the plan

ADR-0017 also records the token refresh and Chrome results.
