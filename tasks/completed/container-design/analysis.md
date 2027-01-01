# Analysis — Design for containers

## Summary

Three design questions have to be settled before the services move into containers: how browser and containers agree on one Keycloak address, how images are built, and what the networks let through. I ran the address question in throwaway containers, because the idea first proposed (keep `localhost` as the issuer) turned out not to work for the Gateway through configuration alone. Recommended: one shared name, `keycloak.localhost:9090`, used by everyone; a simple multi-stage `Dockerfile` per service; two compose networks. ADR-0009, 0010 and 0014 can be reconfirmed.

## Current behaviour

- Compose runs Postgres and Keycloak only, published on all interfaces: `"5432:5432"`, `"8081:8080"` (`docker/docker-compose.yml`). The services run on the host and bind to all interfaces (T40, TB7).
- Every service checks that the token's `iss` equals `http://localhost:8081/realms/secure-shop` and fetches the signing keys from the same address (`spring.security.oauth2.resourceserver.jwt.issuer-uri`).
- The Gateway reads **all** of Keycloak's addresses at startup from its `issuer-uri`: login page, token endpoint, keys and logout. `SecurityConfig.logoutSuccessHandler` needs the logout address from that discovery.
- User Service calls Keycloak's admin API at `keycloak.admin.base-url`.
- No service has a Dockerfile. None has Actuator, so there is no health endpoint (it comes in step 4, #02 Phase 2).
- CI: `build-service.yml` uses three GitHub actions by tag (`@v4`). No workflow has a `permissions` block. The repository's default token is read-only.

## Keycloak address: what I ran

2027-01-01. Keycloak 26.5.2, Postgres 16, the current Gateway and User Service jars in `eclipse-temurin:21-jre`, random secrets, own networks, removed afterwards. Each flow: browser login, `/auth/me`, a relayed call to User Service, logout.

| Design | Result |
|---|---|
| **A1.** Issuer `localhost:9090`; Gateway's `issuer-uri` = `localhost:9090` | Gateway doesn't start: `Connection refused`. In a container, `localhost` is the container itself |
| **A2.** Issuer `localhost:9090`, `KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true`; Gateway's `issuer-uri` = `keycloak:8080` | Gateway doesn't start: the issuer in Keycloak's reply "did not match the requested issuer" |
| **A3.** As A2, but each Keycloak address set by hand in the Gateway, no `issuer-uri` | Login and relay work. **Logout only ends the Gateway session:** it redirects to `/`, not to Keycloak, so the next login skips the password. Spring also has no issuer to compare the ID token with (from knowledge of Spring Security, not tested) |
| **B.** `http://keycloak.localhost:<port>` everywhere; Keycloak listens on that same port inside the network, under that network alias | **Everything works, configuration only:** login, relay, logout redirects to Keycloak |

User Service started with both A (issuer `localhost`, `jwk-set-uri` internal) and B. Only the Gateway rules A1 to A3 out.

`keycloak.localhost` outside containers, on this Mac (macOS 26.7.5): Python and Java resolve it to loopback, and Java fetched the realm from it. Names under `.localhost` are reserved for loopback. Chrome and Firefox resolve them on their own. Safari uses the macOS resolver, and there are reports of failures before macOS 26 ([WebKit 160504](https://bugs.webkit.org/show_bug.cgi?id=160504)). The fix there is one line in `/etc/hosts`. Not tried: a real browser, Windows, Linux.

## Options

### 1. Keycloak address (ADR-0017)

| Option | Pros | Cons |
|---|---|---|
| **B. One name everywhere: `keycloak.localhost:9090`** | Configuration only; same address in the browser, containers and IDE runs; full issuer check and logout stay | Login address changes from `localhost`; older macOS or some Linux setups need an `/etc/hosts` line; Keycloak's port must be the same inside and outside |
| A3. `localhost` issuer, addresses set by hand | `localhost` in the browser | Loses Keycloak logout; loses the ID token issuer check |
| A4. `localhost` issuer, Gateway code that reads discovery from the internal address | Keeps `localhost`, logout and issuer check | Custom security code for a local setup; not tried |
| `host.docker.internal` as the one name | One address, no alias | Containers leave the network to come back in through the host; not available everywhere by default |

### 2. Image build (ADR-0018)

| Option | Pros | Cons |
|---|---|---|
| **Dockerfile per service, multi-stage (Maven build, then JRE)** | `docker compose up --build` needs only Docker on a new laptop; every layer is visible; it is what step 4 hardens | CI compiles twice (tests, then image); four similar files |
| Dockerfile that copies a jar built outside | Smallest file, quick | Needs Java and a Maven build first; the image can contain a stale jar |
| Buildpacks (`spring-boot:build-image`) | No Dockerfile; non-root by default | Already hardened, so step 4 has little to do and learn; large builder image; less control |
| Jib | Fast, no Docker daemon needed | A new Maven plugin; not usable by `docker compose build`; hides the layers |

### 3. Networks

| Option | Pros | Cons |
|---|---|---|
| **Two: `app` (Gateway, services, Keycloak) and `data` (Postgres, three services)** | The Gateway and Keycloak, the two that face the browser, can't reach Postgres at all | A few more lines |
| One network | Simplest | Anyone who takes over the Gateway can try `postgres`/`postgres` (T32) |

## Blast radius

New or changed in the threat model:

| ID | Threat | Proposed score | Fixed in |
|---|---|---|---|
| T40 | Direct service calls bypass the Gateway | 13 High | Step 3, `containerize-services`; a test proves the ports are closed |
| T27, T32, T42 | Default passwords reachable from the network | 15 High | Stays step 4. Step 3 already takes them off the local network: Keycloak on `127.0.0.1`, Postgres not published |
| T45 (new) | Code execution in a service runs as root in its container, with a writable filesystem | 3/1/1/3/2 = 10 Medium | 4 |
| T46 (new) | A GitHub action or base image is replaced under the same tag and runs in our build | 3/1/2/3/2 = 11 Medium | 3: pin actions to commit hashes, read-only `permissions` in every workflow; base image digests in step 4 |
| T47 (new) | A secret ends up in an image layer | 3/1/2/3/1 = 10 Medium | 3: `.dockerignore`, secrets only at runtime; secret and image scans check it |

Keycloak's admin console shares its port with the login page, so publishing one publishes both. `127.0.0.1` limits it to this machine.

`127.0.0.1` also covers the first open item of finding #28 (what enforces "local only"). The other two stay open.

## ADR rechecks

| ADR | Trigger | Finding |
|---|---|---|
| 0009, no auth on Order → Product | Shared network | Reconfirm. The call still reads only public data, and only our containers share the network. Step 5 secures it |
| 0010, dev login | First shared environment | Reconfirm. One laptop isn't a shared environment. The compose stack runs without the `dev` profile by default, so dev login is off there |
| 0014, no TLS | A service URL is no longer `localhost` | Reconfirm. The decision rests on "one machine", which still holds. Its Verification lines about `localhost` URLs need an update |
| 0001, Keycloak | Memory blocks the stack | Measured: Keycloak about 660 MiB, a service about 380 MiB, Gateway about 300 MiB, so roughly 2.2 GiB for all six. Docker has 11.6 GiB here. Does not fire |

## Recommendation

Option B, multi-stage Dockerfiles, two networks. If `keycloak.localhost` fails on a machine you need to support and an `/etc/hosts` line isn't acceptable, A4 is the fallback.

## Decisions (all approved by Fahim 2027-01-01)

1. Keycloak's address becomes `http://keycloak.localhost:9090` everywhere. This replaces the earlier proposal to keep `localhost`.
2. Multi-stage `Dockerfile` per service.
3. Two networks, so the Gateway and Keycloak can't reach Postgres.
4. Order Service moves to `8081` (read from "8080 for gateway and later for others"); Product `8082` and User `8083` stay.
5. Dev login is off in the default stack, and the debug compose file turns it on for Postman and the harness.

## ADR needed?

Two new ones: 0017 (Keycloak address) and 0018 (image build). Both are hard to change later and have real alternatives. Networks and ports go into `system.md` and the register. For 0009, 0010 and 0014, a dated "reconfirmed" row in the review record; no decision text changes.
