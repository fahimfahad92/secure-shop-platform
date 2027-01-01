# STRIDE — E7 Keycloak

Legend, status values and how to update: [../README.md](../README.md). Diagram and IDs (`E…`, `F…`, `TB…`): [../system.md](../system.md). Scores and status per threat: [../risk-register.md](../risk-register.md).

| ID | STRIDE | Threat | Control today | Gap |
|---|---|---|---|---|
| T25 | S | Password guessing on the login page or token endpoint | Registration enforces 8+ characters (`RegisterRequest`) | `bruteForceProtected: false`, no realm password policy, no MFA |
| T26 | S | Direct password grant: `secure-shop-test-client` has direct access grants on in the realm itself, whatever the Gateway profile. With its secret, anyone exchanges username + password for tokens straight at Keycloak (no PKCE, no login page) and calls services directly (F11) with all three audiences | Secret in `docker/.env` | The client exists wherever the realm is imported |
| T27 | E | Keycloak admin console with `admin`/`admin` (TB7): full control of users, roles, clients, secrets and signing keys | Since 2027-01-01 the port is bound to `127.0.0.1`, so the network can't reach it (`docker/docker-compose.yml`) | Default credentials hardcoded in `docker-compose.yml` (step 4) |
| T28 | R | No record of logins, failed logins or admin changes | — | `eventsEnabled: false`, `adminEventsEnabled: false` |
| T29 | E | Stolen refresh token stays usable for the SSO session (idle 30 min, max 10 h) | Tokens live only in the Gateway session; access token 5 min | Refresh rotation off (documented gap) |
| T43 | S | Seeded users with a committed password: `adminuser`/`test` (`admin` realm role) and `testuser`/`test` are imported with the realm. Anyone who has read the repo logs in as admin through the normal Gateway login and can change or delete the catalog; with T26 also straight at the token endpoint | Dev-only fixtures by decision (ADR-0006). From the LAN: Gateway redirect URI and issuer are `localhost`; test client needs its secret; `admin-cli` tokens lack the services' audience | The users exist wherever the realm is imported; ports published on all interfaces (TB7) |
| T30 | D | Keycloak down: no login, no refresh, no registration | Services keep validating with cached JWKS | Single instance (accepted for this project) |

