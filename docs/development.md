# Development

Running the stack locally, trying it out, testing, and CI.

## Ports

| What | Port | Can be opened |
|---|---|---|
| Gateway | `8080` | Always |
| Keycloak | `9090` | Always |
| Order Service | `8081` | With the debug file |
| Product Service | `8082` | With the debug file |
| User Service | `8083` | With the debug file |
| Postgres | `5432` | With the debug file |

Only from this computer, never from the network.

Use `http://keycloak.localhost:9090` for Keycloak, not `localhost:9090`: the address is part of every token ([ADR-0017](adr/0017-one-keycloak-address-for-browser-and-containers.md)). If the name doesn't work on your computer, add `127.0.0.1 keycloak.localhost` to the hosts file (`/etc/hosts`, on Windows `C:\Windows\System32\drivers\etc\hosts`).

The ports changed on 2027-01-01. With a Keycloak folder from before that, see [Moving an older realm to the new ports](keycloak-setup.md#moving-an-older-realm-to-the-new-ports). In Postman, import the collection again and set `clientSecret`.

## Run the full stack

You need Docker and Python 3.9 or later.

1. Create the secrets file (first time only):
   ```bash
   python3 e2e/run.py setup
   ```
   It checks the tools and fills `docker/.env` with three random values. By hand: copy `docker/.env.example` to `docker/.env` and fill them in (`openssl rand -hex 32`). Details: [keycloak-setup.md](keycloak-setup.md).

2. Start everything:
   ```bash
   docker compose -f docker/docker-compose.yml up -d --wait
   ```
   The first time takes a few minutes, because it downloads the base images and Maven packages. It returns once all six containers are healthy.

3. Stop it. Your data stays in `docker/postgres-data/` and `docker/keycloak-data/`:
   ```bash
   docker compose -f docker/docker-compose.yml down
   ```

After a code change, run `up` again. It rebuilds what changed; `--build` isn't needed.

### With the internal ports open

Postman's service folders, the curl files and a database client need the internal ports. Dev login is on here and off in the normal setup:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.debug.yml up -d --wait
```

To go back, run `up` without the debug file.

### Services from the IDE or Maven

Needs JDK 21. Start only Postgres and Keycloak in Docker:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.debug.yml up -d --wait postgres keycloak
set -a; . docker/.env; set +a

cd backend/product-service && ./mvnw spring-boot:run   # one terminal per service
cd backend/order-service   && ./mvnw spring-boot:run
cd backend/user-service    && ./mvnw spring-boot:run
cd backend/gateway         && ./mvnw spring-boot:run -Dspring-boot.run.profiles=dev
```

- Drop `-Dspring-boot.run.profiles=dev` to run the Gateway without dev login.
- A service and its container can't run at the same time: they use the same port.
- The Gateway's container can't reach a service in the IDE. To debug one service through the Gateway, run the Gateway on the host too.
- Services started this way can be reached from the network. Only the containers are closed.

Each service creates its own schema with Flyway on first start. The product catalog starts empty.

<details>
<summary>Start order and what needs what</summary>

| Service | Needs running first | Needs secret |
|---|---|---|
| Product Service | Postgres | None |
| Order Service | Postgres. Product Service only when an order is placed | None |
| User Service | Postgres. Keycloak only when someone registers | `KEYCLOAK_ADMIN_CLIENT_SECRET` |
| Gateway | Keycloak (reads its discovery document at startup) | `KEYCLOAK_GATEWAY_CLIENT_SECRET`, plus `KEYCLOAK_TEST_CLIENT_SECRET` with the `dev` profile |

All three resource servers fetch Keycloak's signing keys on the first request that carries a token, so they start without Keycloak.

</details>

<details>
<summary>Running from IntelliJ</summary>

- Set the three secrets as environment variables in each run configuration, or as user environment variables in the OS.
- If you set them in the OS, restart IntelliJ completely. A program only sees the environment variables that existed when it started, and IntelliJ passes its own environment to the apps it runs.
- A missing secret stops the Gateway and User Service at startup with a message naming the variable. Without that check, Spring Boot would start with the literal text `${...}` as the secret and fail later with `401` from Keycloak.

</details>

## Try it

### Postman

Import [`postman/secure-shop-platform.postman_collection.json`](../postman/secure-shop-platform.postman_collection.json) and set the `clientSecret` collection variable to your `KEYCLOAK_TEST_CLIENT_SECRET`.

| Folder | Talks to | Start with |
|---|---|---|
| Auth | Keycloak directly | **Get Token** or **Get Admin Token**. Stores the token for the service folders |
| Gateway (BFF) | Gateway `:8080` | **Dev Login (testuser)**. Needs the Gateway's `dev` profile |
| Product Service | Product `:8082` directly | **Auth → Get Admin Token** for writes |
| Order Service | Order `:8081` directly | **Auth → Get Token** |
| User Service | User `:8083` directly | **Register**, then **Auth → Get Token (registered user)** |

The catalog starts empty. Create a product first (Product Service → **Create Product (admin)**), or orders fail with `400` for an unknown product.

The folders that call services directly skip the Gateway and send the bearer token themselves. They test each service's own security. The Gateway folder tests the flow a real browser uses.

### curl

| Service | File |
|---|---|
| Gateway | Examples in [gateway.md → Dev login](services/gateway.md#dev-login) |
| Product Service | [`postman/product-service-curl.md`](../postman/product-service-curl.md) |
| Order Service | [`postman/order-service-curl.md`](../postman/order-service-curl.md) |
| User Service | [`postman/user-service-curl.md`](../postman/user-service-curl.md) |

### Browser

Open `http://localhost:8080/oauth2/authorization/keycloak`, log in as `testuser` / `test`, and you land on `/auth/me`. Log out with `POST /logout` (needs the CSRF header, so use Postman or curl, or the frontend later).

## Database connections

Same settings in order, product and user service (`application.properties`), from findings #4 and #29:

| Setting | Value | Why |
|---|---|---|
| `spring.jpa.open-in-view` | `false` | A request holds a connection only while a repository call (or a transaction) runs, not until the response is written. No entity has lazy associations, so nothing relies on it |
| `spring.datasource.hikari.pool-name` | `<service>-pool` | Tells the three pools apart in logs and metrics (all were `HikariPool-1`) |
| `spring.datasource.hikari.maximum-pool-size` | `5` | Three services × 5 = 15 connections, far under Postgres' default `max_connections` of 100. Tune it from a load test, not by guess |
| `spring.datasource.hikari.minimum-idle` | `2` | Keeps the laptop footprint small; the pool grows to 5 on demand |
| `spring.datasource.hikari.connection-timeout` | `3000` ms | Fail fast: a request that can't get a connection in 3 s gets a `503` with `Retry-After: 1`, instead of tying up a web thread for Hikari's default 30 s |
| `spring.datasource.hikari.leak-detection-threshold` | `2000` ms | Logs a WARN `Connection leak detection triggered` with the stack trace of where any connection held over 2 s was borrowed. On everywhere, tests included |

- **A leak-detection WARN** doesn't always mean a leak. It means a connection was held over 2 s: a slow query, or slow work inside a transaction. The stack trace shows where the connection was taken. Treat it as a bug to look at, not as noise to silence by raising the threshold.
- **A pool timeout** answers `503` `"Service temporarily unavailable, try again later"` with `Retry-After: 1`. The client never sees a database detail or a stack trace; the log level tells the cases apart (finding #31):
  - **Pool busy, database healthy:** WARN `DB pool exhausted: <pool> - Connection is not available, request timed out after 3000ms (total=, active=, idle=, waiting=)`. Load: look at slow queries or long holds (leak WARNs).
  - **Database unreachable:** ERROR `DB unreachable: ...` with the cause's stack trace (e.g. `PSQLException: Connection to localhost:5432 refused`). Hikari attaches its last connection failure as the cause. Right after a short blip that cause can linger until Hikari reconnects, so a busy timeout may log at ERROR for a moment.
- **Other failures to open a transaction** answer `500` `"Internal error"` and log at ERROR with the stack trace.

## Tests

```bash
cd backend/<service> && ./mvnw verify
```

| Service | Needs Docker | How |
|---|---|---|
| Gateway | No | One stub HTTP server plays Keycloak and the three services |
| Product, Order, User | Yes | Testcontainers Postgres, real RS256 test tokens, Keycloak and service calls mocked |

How each service's tests work is in its own doc under [services/](services/).

### Full-stack check

`python3 e2e/run.py` starts everything with real Keycloak and Postgres, runs the whole flow and stops again. It uses its own containers and data. Run it after a change to security rules, the Gateway, the realm, a call between services, or the Java version or base image ([ADR-0017](adr/0017-one-keycloak-address-for-browser-and-containers.md)). Details: [e2e/README.md](../e2e/README.md).

### Architecture tests

These fail the build when code breaks a design rule. They need no Docker and no Spring context.

| Test | Service | Rule |
|---|---|---|
| `TransactionalBanTest` | Order, Product, User | No `@Transactional` outside the repositories ([ADR-0015](adr/0015-no-transactional-failures-recorded-as-state.md)) |
| `OrderStatusWriteTest` | Order | No production code uses `Order.setStatus` ([ADR-0016](adr/0016-order-status-changes-only-through-actions.md)) |

- **The list only shrinks.** `STILL_TRANSACTIONAL` in `TransactionalBanTest` names the methods that still carry the annotation. Don't add to it. When you remove an annotation, delete its line.
- **Write ArchUnit rules as plain JUnit `@Test` methods** with the core `archunit` library, not `@ArchTest` from `archunit-junit5`. Surefire 3.5.3, which Spring Boot 3.5.5 manages, reports `Tests run: 0` for `@ArchTest` rules and passes the build on a violation.

## Formatting

All four services use `google-java-format` (AOSP style, 4-space indent) through `spotless-maven-plugin`. CI fails on unformatted code.

```bash
./mvnw spotless:apply    # fix
./mvnw spotless:check    # what CI runs
```

## CI

GitHub Actions builds each service on its own.

| Workflow | Runs when |
|---|---|
| `order-service.yml` | A PR to `main` or a push to `main` touches `backend/order-service/**`, or **Run workflow** in the Actions tab |
| `product-service.yml` | Same, for `backend/product-service/**` |
| `user-service.yml` | Same, for `backend/user-service/**` |
| `gateway.yml` | Same, for `backend/gateway/**` |
| `build-service.yml` | Never directly. The four above call it with a service name |

Each run has two jobs. One does `./mvnw spotless:check`, then `./mvnw verify`, and uploads the surefire reports as an artifact (kept 7 days). The other builds the service's image and throws it away. Testcontainers uses the runner's own Docker, so no service containers are declared.

<details>
<summary>Notes</summary>

- Path filters mean a change in one service doesn't rebuild the others, and each service gets its own check on the PR.
- A new service needs one more small caller workflow, not a copy of the build steps.
- `mvnw` must be executable in git (`100755`). A file added from Windows gets `100644`, and the Linux runner fails with "Permission denied". Fix: `git update-index --chmod=+x backend/<service>/mvnw`.
- Actions are pinned to a commit, with the version as a comment, and the workflow token is read-only (T46).
- Scanners come next in [step 3](roadmap.md).

</details>

## Resetting local data

<details>
<summary>Start over with empty databases or a fresh realm</summary>

```bash
docker compose -f docker/docker-compose.yml down
rm -rf docker/postgres-data      # all orders, products, profiles
rm -rf docker/keycloak-data      # realm re-imported, registered users gone
docker compose -f docker/docker-compose.yml up -d
```

Both folders are gitignored. Delete only one of them if you only want to reset one side, but remember the link between them: profiles and orders point to Keycloak user ids. `testuser` and `adminuser` keep their ids across a re-import; users from `/users/register` don't come back.

</details>
