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
| One ordinary name everywhere, e.g. `http://keycloak.test:9090` | Same single issuer; no special meaning, so every client in a container follows the network alias, `curl` included | Every machine needs a hosts-file line before the first login; browsers don't treat plain HTTP at this name as a secure context, which Keycloak's own consoles may need (not tested) |
| `localhost` as the issuer, internal addresses set by hand in the Gateway | Familiar address in the browser | No discovery, so the Gateway doesn't know the logout address and the Keycloak session survives a logout; the ID token's issuer isn't checked |
| `localhost` as the issuer, Gateway code that reads discovery from the internal address | Familiar address; logout and issuer check stay | Custom code in the login path that only the local setup needs |
| `host.docker.internal` for everyone | One address, no network alias | Traffic leaves the container network and comes back through the host; not available by default on Linux; the browser's machine has to resolve it too |

## Decision outcome

**Chosen: `http://keycloak.localhost:9090` for everyone.**

- **On the host**, names under `.localhost` are reserved for loopback (RFC 6761), so the name leads to the published port
- **In the containers we override that meaning on purpose:** `keycloak.localhost` is a network alias of the Keycloak container. This works because Java asks the container's resolver. A client that applies RFC 6761 itself, such as `curl`, connects to its own container instead
- So nothing in a container may call this name with `curl`, health checks included
- When a commit changes the Java version or base image, the full-stack check (`e2e/`) runs before the merge, because it would show a client that changed its behaviour. Until step 4 pins images by digest, a tag can also change without a commit, and nothing triggers the check then. Accepted: the stack runs only on a developer machine, and the failure is a refused connection, not a wrong server
- Keycloak listens on `9090` inside the network too (`KC_HTTP_PORT`), because the port is part of the issuer
- `KC_HOSTNAME=http://keycloak.localhost:9090` fixes the issuer, whatever address a request used
- Gateway and services use `http://keycloak.localhost:9090/realms/secure-shop` as `issuer-uri`; User Service uses the same host for the admin API
- The port is published on `127.0.0.1` only

The `localhost` options were rejected because one weakens logout and issuer checks, and the other adds security code to avoid an unusual name. `keycloak.test` is the closest alternative and the fallback. It lost because it needs a hosts-file line on every machine, while the chosen name needed none on the Mac it was tested on.

## One-minute answer

The browser and the containers reach Keycloak at one address, `keycloak.localhost:9090`, because a token carries a single issuer and the Gateway refuses to start when the issuer doesn't match. I tried keeping `localhost`, and the Gateway either didn't start or lost the logout at Keycloak. The cost is a name that officially means loopback: inside containers we override it, which Java accepts and `curl` doesn't, and some machines need a hosts-file line.

## Consequences

### Positive

- One value to configure, the same in every environment on a laptop
- The Gateway's code doesn't change

### Negative (residual risk)

- **Name resolution depends on the machine.** Safari uses the macOS resolver, and failures are reported before macOS 26 ([WebKit 160504](https://bugs.webkit.org/show_bug.cgi?id=160504)). Linux depends on its resolver setup. Fix: `127.0.0.1 keycloak.localhost` in `/etc/hosts`
- **Safari may refuse Keycloak's `Secure` cookies over HTTP** ([WebKit 232088](https://bugs.webkit.org/show_bug.cgi?id=232088)), and a hosts-file line doesn't fix that. Not tested; Chrome works
- **The override depends on the client.** If a Java or base image update starts treating `.localhost` as loopback, the client connects to itself. It fails with a refused connection, not by reaching a wrong server. The Gateway contacts Keycloak at startup, so it wouldn't start. The services are expected to start and then refuse every token, which the full-stack check catches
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

Who follows the alias inside a container, same day:

| Client | Result |
|---|---|
| Java 21, `eclipse-temurin` Ubuntu and Alpine images | Reaches Keycloak, `200` |
| `wget`, Alpine image | Reaches Keycloak |
| `curl` 8.18, Ubuntu image | Connects to itself: connection refused |
| Java 21 with the name forced to loopback | Connection refused |

- These logins ran from a script. Python and Java on macOS 26.7.5 resolve the name without setup
- Chrome on the same Mac: login to Keycloak's account page worked (Fahim, 2027-01-01), so Chrome resolves the name and accepts Keycloak's `Secure` cookies over HTTP there
- Token refresh: passed in the full-stack check on 2027-01-01, with the services on the host (`port-renumber`)
- Chrome: login through the Gateway worked the same day (Fahim), with the services on the host
- With all services in containers: login, relay, logout and token refresh pass in the full-stack check, 2027-01-01 (`containerize-services`)
- Chrome: login through the Gateway with all services in containers worked the same day (Fahim)
- **Not verified yet:** Safari and Firefox; Windows; Linux
- `containerize-services` runs the full-stack check (`e2e/`) against this setup

## Migration path

If the name stops working in containers: `keycloak.test`, with a hosts-file line on each machine. Only configuration changes.

Step 9 (AWS) replaces the name with a real domain and HTTPS. Only configuration changes: the same property in each service, `KC_HOSTNAME`, and the realm's redirect addresses.

## Revisit trigger

- A browser or system we need can't use the name, even with an `/etc/hosts` line
- A Java or base image update makes a service treat `.localhost` as loopback
- The stack leaves one machine (step 9)

## Review record

| Round | Date | Reviewer | Score | Verdict |
|---|---|---|---|---|
| 1 | 2027-01-01 | architecture-kata-reviewer | 8/10 | REVISE (defense held; ADR missing container-side override, detection trigger, `keycloak.test` fallback) |
| 2 | 2027-01-01 | architecture-kata-reviewer | 9/10 | ACCEPT. Defense: passed 2027-01-01 |
