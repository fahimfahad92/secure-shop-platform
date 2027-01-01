# BUG-001 — Gateway answers `500` instead of `401` when the token refresh fails

| | |
|---|---|
| Status | Open |
| Severity | MINOR |
| Service | gateway |
| Found | 2027-01-01, full-stack check, scenario `token_refresh` |
| Scheduled | Later (not critical, Fahim 2027-01-01). Before step 6b at the latest: the frontend needs the `401` |

**Where:** `backend/gateway/src/main/java/com/fahim/gateway/config/RouteConfig.java:94`, `relayRoute`: `.onError(ClientAuthorizationException.class, RouteConfig::sessionExpired)`

**What:** When the access token is about to expire and Keycloak refuses the refresh token (session ended, revoked or expired), every relayed route answers `500` with Spring's default error page. The code, [`gateway.md`](../../docs/services/gateway.md), [`architecture.md`](../../docs/architecture.md) and ADR-0012 all say `401`, log in again.

**Why it matters:**
- A client can't tell "log in again" from a server fault, so a frontend would show an error instead of the login.
- Each such request logs an ERROR with a stack trace for a normal event.
- No access leak: nothing is forwarded to a service.

**Reproduce:**
1. `python3 e2e/run.py up`, then `python3 e2e/run.py test token_refresh`
2. By hand: log in, end the user's session in the Keycloak admin console, wait until the access token has under 60 s left (`accessTokenLifespan` is 300 s), call `GET /orders` through the Gateway.

**Root cause:** `RouterFunctionBuilder.build()` puts the error handlers after the filters in the chain, so they are the innermost part and cover only the forwarded call. `tokenRelay()` is a filter, it runs outside them, and its `ClientAuthorizationException` is never caught. Read in the Spring WebMVC 6.2.5 source; the Gateway runs 6.2.10 and the stack trace shows the same behaviour.

**Fix direction:** catch the exception in a filter registered before `tokenRelay()`, so that it wraps it, and drop the `.onError` line. Not tried yet.

**Tests:** no Gateway test covers a failed refresh. Add one with `StubServer` answering `400 invalid_grant` on the token endpoint: `401`, and nothing forwarded.

**Also check:** what the Gateway answers when Keycloak is down during a refresh. ADR-0012 says `401` and counts on the same line of code. Not tested.

**When done:** remove the `known_issue` marker in `e2e/scenarios.py` and the notes in `gateway.md` and `architecture.md`.
