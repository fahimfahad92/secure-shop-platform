# 0017. One Keycloak address for the browser and the containers: `keycloak.localhost:9090`

| | |
|---|---|
| Status | Proposed |
| Date | 2027-01-01 |
| Category | architecture |
| Impact | high |
| Deciders | Fahim |
| Step | 3 (#04 Phase 0) |
| Drivers | #04 Phase 0; T40 (13 High); [ADR-0001](0001-keycloak-as-the-only-authorization-server.md), [ADR-0002](0002-bff-tokens-stay-in-the-gateway.md) |
| Supersedes | — |
| Superseded by | — |

## Context and problem statement

Until step 3 the services run on the host, so browser and services both reach Keycloak at `localhost`. Once the services run in containers that stops being true: inside a container, `localhost` is the container itself.

A token names the address of the Keycloak that issued it (`iss`), and every service refuses a token with a different one. The Gateway depends on the address even more: it reads Keycloak's login, token, key and logout addresses from its `issuer-uri` at startup, and refuses to start if the reply names another issuer.

At which address do the browser, the Gateway and the services reach Keycloak?

## Decision drivers

- Browser login, token refresh and logout at Keycloak all keep working
- Every issuer check stays on
- The same setup works in containers and from the IDE
- No custom security code for a local setup

## Considered options

| Option | Pros | Cons |
|---|---|---|
| **One name everywhere: `http://keycloak.localhost:9090`** | Configuration only; one issuer value for browser, containers and IDE; full logout and issuer checks; Keycloak's cookies no longer share the host `localhost` with the Gateway's | Unusual name; some systems need a line in `/etc/hosts`; Keycloak's port must be the same inside and outside the network |
| `localhost` as the issuer, internal addresses set by hand in the Gateway | Familiar address in the browser | No discovery, so the Gateway doesn't know the logout address and the Keycloak session survives a logout; the ID token's issuer isn't checked |
| `localhost` as the issuer, Gateway code that reads discovery from the internal address | Familiar address; logout and issuer check stay | Custom code in the login path that only the local setup needs |
| `host.docker.internal` for everyone | One address, no network alias | Traffic leaves the container network and comes back through the host; not available by default on Linux; the browser's machine has to resolve it too |

## Decision outcome

**Chosen: `http://keycloak.localhost:9090` for everyone.**

- Names under `.localhost` are reserved for loopback (RFC 6761), so on the host the name leads to the published port. In the compose network, `keycloak.localhost` is an alias of the Keycloak container
- Keycloak listens on `9090` inside the network too (`KC_HTTP_PORT`), because the port is part of the issuer
- `KC_HOSTNAME=http://keycloak.localhost:9090` fixes the issuer, whatever address a request used
- Gateway and services use `http://keycloak.localhost:9090/realms/secure-shop` as `issuer-uri`; User Service uses the same host for the admin API
- The port is published on `127.0.0.1` only

The familiar-address options were rejected because one weakens logout and issuer checks, and the other adds security code to avoid an unusual name.

## One-minute answer

The browser and the containers reach Keycloak at one address, `keycloak.localhost:9090`, because a token carries a single issuer and the Gateway refuses to start when the issuer doesn't match. I tried keeping `localhost`, and the Gateway either didn't start or lost the logout at Keycloak. The cost is an unusual name that some machines have to add to their hosts file.

## Consequences

### Positive

- One value to configure, the same in every environment on a laptop
- The Gateway's code doesn't change

### Negative (residual risk)

- **Name resolution depends on the machine.** Safari uses the macOS resolver, and failures are reported before macOS 26 ([WebKit 160504](https://bugs.webkit.org/show_bug.cgi?id=160504)). Linux depends on its resolver setup. Fix: `127.0.0.1 keycloak.localhost` in `/etc/hosts`
- **The admin console shares the port** with the login page, so it is published too. `127.0.0.1` keeps it on this machine; its default password is T27 (step 4)
- **Plain HTTP stays** ([ADR-0014](0014-accept-no-tls-local-rnd.md)). On the compose network the traffic is readable to whoever controls a container on it
- **An existing local realm keeps its old addresses**, because Keycloak imports the realm only once. `port-renumber` documents what to do

## Verification

Run on 2027-01-01 with Keycloak 26.5.2 and the Gateway and User Service jars in containers:

| Setup | Result |
|---|---|
| Chosen option | Login, `/auth/me`, a relayed call to User Service and the redirect to Keycloak's logout all worked |
| `localhost` as the Gateway's `issuer-uri` | Gateway didn't start: connection refused |
| `localhost` as the issuer, internal address as `issuer-uri` | Gateway didn't start: issuer mismatch |
| `localhost` as the issuer, addresses set by hand | Login worked; logout redirected to `/`, not to Keycloak |

- These logins ran from a script. Python and Java on macOS 26.7.5 resolve the name without setup
- Chrome on the same Mac: login to Keycloak's account page worked (Fahim, 2027-01-01), so Chrome resolves the name and accepts Keycloak's `Secure` cookies over HTTP there
- **Not verified yet:** the login through the Gateway in a real browser (`containerize-services`); Safari and Firefox; Windows; Linux
- `containerize-services` runs the full-stack check (`e2e/`) against this setup

## Migration path

Step 9 (AWS) replaces the name with a real domain and HTTPS. Only configuration changes: the same property in each service, `KC_HOSTNAME`, and the realm's redirect addresses.

## Revisit trigger

- A browser or system we need can't use the name, even with an `/etc/hosts` line
- The stack leaves one machine (step 9)

## Review record

| Round | Date | Reviewer | Score | Verdict |
|---|---|---|---|---|
