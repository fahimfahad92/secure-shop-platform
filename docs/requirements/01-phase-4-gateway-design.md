# Phase 4 — API Gateway (BFF): Design

**Status:** built 2026-10-03, merged 2026-10-04 (PR #5). This is the design as written then; [docs/services/gateway.md](../services/gateway.md) describes the Gateway today. 22 Gateway tests passed at the time. End-to-end checks against the live stack also passed: dev login, browser Authorization Code + PKCE through the real Keycloak login form, relay, CSRF, and both logouts. Fahim said yes to all three open questions (see "Decisions on open questions" at the end) and asked for the dev login API (section 5b).

> Ports and the Keycloak address in this document are the ones of that time. Today's are in [development.md](../development.md#ports).

## What the Gateway is

One Spring Boot service on `:8090`. It is the only thing a browser talks to.

```
Browser ──cookie──► Gateway :8090 ──Bearer──► Order :8080 / Product :8082 / User :8083
                       │  ▲
          auth code    │  │ tokens (back channel)
          + PKCE       ▼  │
                     Keycloak :8081
```

- Logs users in with Authorization Code + PKCE through the `secure-shop-gateway` client.
- Keeps the access, refresh and ID tokens in the server-side session. The browser gets one `HttpOnly` session cookie and never sees a token.
- Proxies API calls and swaps the cookie for `Authorization: Bearer <access token>` (token relay).
- Refreshes the access token on its own when it expires.
- Coarse rule only: "is there a logged-in session?" The scope, role, audience and ownership checks stay in the services, which validate every token themselves.

## Decisions

### 1. Stack

| Choice | Decision | Why |
|---|---|---|
| Gateway library | Spring Cloud Gateway **Server Web MVC** (`spring-cloud-starter-gateway-server-webmvc`) | The other three services are servlet/Spring MVC. Same programming model, same test style (MockMvc), no Reactor. The WebFlux gateway would be the one odd service out |
| Release train | Spring Cloud **2025.0.x** BOM with Boot **3.5.5** | 2025.0 is the train built for Boot 3.5 (ships Gateway 4.3.x) |
| Login | `spring-boot-starter-oauth2-client` (`oauth2Login`) | Standard Spring Security, and `tokenRelay()` builds on its `OAuth2AuthorizedClientManager` |
| Routes | Java DSL (`RouterFunction` beans) | Public and private routes sit side by side and are type-checked. Easier to test than YAML |
| Session | Plain in-memory `HttpSession` | One Gateway instance in v1. Spring Session + Redis only matters when there are two, so not now |

### 2. Login, PKCE, logout, refresh

- **Client registration id `keycloak`.** It must be exactly this: the redirect URI already set on the Keycloak client is `http://localhost:8090/login/oauth2/code/keycloak`.
- **Start login:** a browser goes to `GET /oauth2/authorization/keycloak` → Keycloak login page → back to the callback → session created → redirect to `/auth/me`.
- **PKCE must be turned on explicitly.** Spring Security 6.x adds PKCE automatically only for *public* clients. `secure-shop-gateway` is confidential, and Keycloak is set to require `S256`, so without it Keycloak rejects every login. Fix: a `DefaultOAuth2AuthorizationRequestResolver` with `OAuth2AuthorizationRequestCustomizers.withPkce()`. A test asserts `code_challenge` and `code_challenge_method=S256` are on the redirect.
- **`GET /auth/me`:** small Gateway endpoint returning `username`, `sub` and realm roles from the session. It never returns tokens. It's how Postman (and later Next.js) asks "am I logged in?".
- **Refresh:** automatic. The authorized-client manager uses the refresh token when the access token is expired (Keycloak default: 5 minutes). No endpoint needed.
- **Logout:** `POST /logout` invalidates the session **and** sends the browser to Keycloak's end-session endpoint (`OidcClientInitiatedLogoutSuccessHandler`, post-logout redirect `http://localhost:8090/`, already configured on the client). Without the Keycloak half, the Keycloak SSO cookie survives and the next login skips the password, which reads as "logout is broken". Back-channel logout and refresh-token revocation stay in Phase 6 (**open question 1**).

### 3. Routes and access

| Path | Methods | Session needed | Token relayed | Downstream |
|---|---|---|---|---|
| `/products/**` | `GET` | no | no | Product `:8082` |
| `/products/**` | `POST`, `PUT`, `DELETE` | yes | yes | Product `:8082` |
| `/users/register` | `POST` | no | no | User `:8083` |
| `/users/**` | all other | yes | yes | User `:8083` |
| `/orders/**` | all | yes | yes | Order `:8080` |
| `/auth/me` | `GET` | yes | — | Gateway itself |
| `/auth/dev-login` | `POST` | no | — | Gateway itself, **dev profile only** (section 5b) |
| `/oauth2/**`, `/login/**`, `/logout` | — | — | — | Spring Security |
| anything else | — | — | — | `denyAll` |

**`/users/register` is public.** The [requirements](01-oauth2-oidc.md) say "every other route requires a valid session", which would block sign-up: a new user has no session yet. Same reason User Service itself permits it.

**Unauthenticated API call → `401`, not a redirect.** `oauth2Login` defaults to answering any protected request with `302` to Keycloak's login page. That's wrong for an API: Postman gets HTML and `fetch` follows the redirect. API routes use an `HttpStatusEntryPoint(UNAUTHORIZED)`. Login only starts when the client goes to `/oauth2/authorization/keycloak` on purpose.

**Headers going downstream:**
- Strip `Cookie`. The session cookie means nothing to the services and shouldn't leave the Gateway.
- Token relay sets `Authorization`, replacing anything the client sent.
- On public routes a client-supplied `Authorization` header passes through untouched. Product Service validates it and answers `401` if it's bad (tested in the Keycloak cleanup).

### 4. CSRF

Once a cookie authenticates the browser, any site the user visits can make the browser send that cookie with a `POST /orders`. CSRF protection has to be **on** at the Gateway. The services keep it off: they only accept bearer tokens, which a browser never attaches on its own.

- `CookieCsrfTokenRepository.withHttpOnlyFalse()`: token in an `XSRF-TOKEN` cookie, sent back as an `X-XSRF-TOKEN` header. This is the pattern a Next.js frontend uses later. Spring Security 6 loads the token lazily, so the cookie needs the SPA setup from the Spring Security docs to be issued on the first response.
- Required on `POST`/`PUT`/`DELETE` through the Gateway, including `/logout`.
- **Exempt: `POST /users/register`.** There's no session yet, so nothing to forge. Requiring a token there would only add friction to the first call.
- Session cookie: `HttpOnly`, `SameSite=Lax` (`server.servlet.session.cookie.same-site=lax`). `Secure` is off locally because it's plain HTTP. It must be on behind HTTPS (note for project #02).

### 5. Testing from Postman/curl

Authorization Code needs a real browser for the Keycloak login form. curl and Postman can't fill it in, and that's by design.

1. Open `http://localhost:8090/oauth2/authorization/keycloak` in a browser and log in as `testuser`/`test`.
2. From the browser devtools, copy the `JSESSIONID` and `XSRF-TOKEN` cookies.
3. Postman: set both as collection variables. A collection pre-request script adds `Cookie: JSESSIONID=…` to every Gateway request, and `X-XSRF-TOKEN` to writes.
4. Run the Gateway folder: public `GET /products` (no cookie), `GET /auth/me`, `POST /orders`, `GET /orders`, logout.

The existing direct-to-service requests stay in the collection, using `secure-shop-test-client` tokens, for testing a service on its own.

This browser flow is the real one and must be exercised at least once for v1. For day-to-day testing, section 5b replaces steps 1–3.

### 5b. Dev login API (testing only)

Requested by Fahim 2026-10-03: a way to get a Gateway session from Postman without a browser.

**`POST /auth/dev-login`** with body `{"username":"testuser","password":"test"}`:

1. The Gateway does a password grant against `secure-shop-test-client`, the dev-only client that already allows direct access grants. `secure-shop-gateway` stays Authorization-Code-only; it doesn't get password grant enabled.
2. It validates the returned ID token and builds the same kind of logged-in session `oauth2Login` would: an `OAuth2AuthenticationToken` in the security context and an `OAuth2AuthorizedClient` under a second client registration, `keycloak-test`.
3. The response matches `/auth/me` (username, `sub`, roles) and sets the `JSESSIONID` and `XSRF-TOKEN` cookies. It never returns a token.

From then on everything works as after a browser login: token relay, automatic refresh (using `keycloak-test`'s credentials, since a refresh token only works for the client that issued it), `/auth/me`, and logout. Postman's cookie jar keeps the cookies for `localhost:8090` on its own. A collection pre-request script copies `XSRF-TOKEN` into the `X-XSRF-TOKEN` header on writes. No copying from the browser.

**Guard rails:** this endpoint takes a raw password, the thing a BFF exists to avoid, so it is fenced off:
- **Off by default.** It only exists when `secure-shop.dev-login.enabled=true`, set in `application-dev.properties` only. Start with `--spring.profiles.active=dev` to get it. Without that, the bean isn't created and the path falls to `denyAll`.
- Logs a `WARN` at startup when enabled.
- Only works against a realm that has `secure-shop-test-client`, which is dev-only by design.
- CSRF-exempt, like `/users/register`, because there's no session to forge yet.
- Tests: `404`/denied when disabled. When enabled: a session is created, the next `GET /orders` relays a bearer token, and the response body contains no token.

**Implementation note:** Spring Security 6.5 still ships the password grant (`AuthorizationGrantType.PASSWORD`, `PasswordOAuth2AuthorizedClientProvider`), but deprecated, and Spring Security 7 (Boot 4) removes it. Either call it in this dev-only class with a comment, or do the token request with a plain `RestClient`. Decide when building. Either way, add it to the Boot 4 upgrade checklist.

### 6. Automated tests (Gateway)

MockMvc plus WireMock standing in for the three services:

- public `GET /products` → forwarded, no `Authorization` header downstream
- `GET /orders` without a session → `401`, nothing forwarded
- `GET /orders` with `oauth2Login()` (spring-security-test) → forwarded with `Authorization: Bearer <token>`, no `Cookie` header downstream
- `POST /orders` with a session but no CSRF token → `403`; with one → forwarded
- `POST /users/register` without a session or CSRF token → forwarded
- `GET /oauth2/authorization/keycloak` → `302` with `code_challenge` and `code_challenge_method=S256`
- `GET /auth/me` → user info, and the body contains no token
- unknown path → denied

Tests configure the client registration with explicit `authorization-uri`/`token-uri`/`jwk-set-uri` instead of `issuer-uri`, so no test needs a running Keycloak.

### 7. Config, CI, repo

- `backend/gateway`, package `com.fahim.gateway`, port `8090`.
- Client secret from `KEYCLOAK_GATEWAY_CLIENT_SECRET` with no default (fail at startup), same name as in `docker/.env`.
- Downstream base URLs as properties (`order-service.base-url` etc.), same style as `product-service.base-url` in Order Service.
- `.github/workflows/gateway.yml`: thin caller of `build-service.yml`, path filter `backend/gateway/**`.
- README: Phase 4 Gateway section, full-stack run order, the browser-login-then-Postman flow.

## Changes to the requirements

Two Phase 4 bullets don't fit a BFF:

- **"`/auth/**` → Keycloak token endpoint"**: the Gateway doesn't proxy Keycloak's token endpoint. Login is the Authorization Code redirect (`/oauth2/authorization/keycloak` → callback), and the token exchange happens on the back channel inside the Gateway. Proxying the token endpoint would hand tokens to the browser, the thing a BFF exists to prevent.
- **"First-line JWT validation (fast path) before proxying private routes"**: no longer meaningful. The Gateway doesn't receive tokens from the client. It gets them itself, directly from Keycloak over the back channel. `oauth2Login` validates the ID token (signature, issuer, audience, nonce). The services keep validating the access token on every request, so the "double validation" layer is now Gateway session + service JWT check.

## Out of scope (later phases)

- Rate limiting on `/users/register` and public `GET /products` → Phase 7 (API4)
- Refresh token rotation + reuse detection, back-channel logout → Phase 6
- CORS: the Gateway is same-origin for anything it serves. The Next.js dev server (`:3000`) question is settled in Phase 5 (rewrites vs CORS)
- Spring Session / Redis, `Secure` cookie, HTTPS → step 4 (#02) or step 9

## Decisions on open questions (Fahim, 2026-10-03)

1. **Keycloak logout in v1:** yes. `POST /logout` ends the Gateway session and the Keycloak SSO session (RP-initiated). Back-channel logout and token revocation stay in Phase 6.
2. **Postman flow:** yes to the browser-login-then-cookies flow (section 5), plus the dev login API (section 5b) for everyday testing.
3. **Branch:** Fahim merges `keycloak-cleanup-phase-4` first; `gateway-phase-4` is branched from the updated `main`.

## References

- [Spring Cloud Gateway Server MVC — TokenRelay filter](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webmvc/filters/tokenrelay.html)
- [Spring Cloud 2025.0 (Northfields) release — Boot 3.5 train, `-server-webmvc` starter rename](https://spring.io/blog/2025/05/01/spring-cloud-2025-0-0-rc1-released)
