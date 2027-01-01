# Full-stack check

Starts the whole system, uses it the way a browser and an attacker would, and stops it again. It covers what the unit and integration tests can't: real Keycloak tokens, the real login form, and the four services talking to each other.

```bash
python3 e2e/run.py
```

Needs Docker with Compose 2.24 or later, JDK 21 and Python 3.9 or later. No packages to install. Exit code: `0` all passed, `1` a check failed, `2` the stack didn't start.

## On a new computer

```bash
git clone https://github.com/fahimfahad92/secure-shop-platform.git
cd secure-shop-platform
python3 e2e/run.py setup
python3 e2e/run.py
```

On Windows, use `python` instead of `python3`.

`setup` checks the tools, the ports and the name `keycloak.localhost`, and says what to fix. It also creates the keys:

| Keys | Where | Used by |
|---|---|---|
| Three client secrets for development | `docker/.env`, created by `setup` if there is none, never overwritten | `docker compose` and the services you start yourself |
| Three client secrets for the check | `.run/`, new on every start, deleted by `down` | This check only |

Each computer has its own keys. Nothing has to be copied from another one, and none of it goes into git. Test users (`testuser`, `adminuser`) come with the realm file.

### Instructions for a Claude session

1. Run `python3 e2e/run.py setup` from the repo root. Exit code `0` means ready, `2` means something is missing.
2. For each `MISSING` line:
   - **Docker not running:** start Docker Desktop, wait until `docker info` works, run `setup` again.
   - **Java, Docker, Compose or Python missing or too old:** tell the user what to install. Don't install it without asking.
   - **`keycloak.localhost` doesn't lead to this computer:** show the user the line to add to the hosts file. It needs admin rights, so let them do it.
   - **Port in use:** say which one and ask. Don't stop a process you didn't start.
   - **`docker/.env` gone but `docker/keycloak-data/` exists:** ask the user. Deleting that folder deletes their local Keycloak users.
3. Run `python3 e2e/run.py`. The first run takes minutes, because it downloads images and Maven packages. Later runs take under a minute.
4. Report the last lines: the counts, every `FAIL` and every `KNOWN`. `KNOWN` is an open bug from [`.review/issues/`](../.review/issues/README.md) and doesn't fail the run. Don't change a check to make it pass. Find out first whether the code or the check is wrong.
5. Never print, commit or copy the contents of `docker/.env` or `e2e/.run/state.json`.
6. Finish with `down` if you used `up`.

## Commands

| Command | What it does |
|---|---|
| `python3 e2e/run.py setup` | Check this computer, create `docker/.env` if there is none |
| `python3 e2e/run.py` | Start, run every scenario, stop |
| `python3 e2e/run.py up` | Build, start and leave running |
| `python3 e2e/run.py test [name ...]` | Run all or some scenarios against the running stack |
| `python3 e2e/run.py down` | Stop, and delete the data |
| `python3 e2e/run.py list` | List the scenarios |

While working on a change, use `up` once and `test <name>` as often as needed. After a code change, run `down` and `up` again: the services run from built jars.

## What is real and what isn't

- **Real:** Keycloak with the committed realm file, Postgres with the Flyway migrations, and the four services from freshly built jars.
- **Separate from development:** own containers (`secure-shop-e2e-*`), no data folders, and new random secrets on every start. `docker/.env` is not read or needed.
- **Same ports as development,** because the realm's redirect URIs are fixed. If a port is in use, `up` stops and names it.
- **Gateway runs with the `dev` profile,** so most scenarios can use dev login. `browser_login` goes through Keycloak's real form.

## Files

| File | Job |
|---|---|
| `run.py` | Commands |
| `setup.py` | Checks for a new computer, `docker/.env` |
| `stack.py` | Build, start, stop |
| `client.py` | HTTP client with cookies and CSRF, Keycloak tokens and admin API |
| `scenarios.py` | The checks |
| `docker-compose.e2e.yml` | Overrides on top of `docker/docker-compose.yml` |
| `.run/` | Service logs, kept after a run. While the stack is up, also its secrets and process ids (git-ignored) |

## Adding a scenario

Write a function in `scenarios.py` that takes `check`, give it a one-line docstring, and add it to `ALL` before `logs`.

- Make your own data with `new_user()`, `new_product()` and `new_order()`, so scenarios don't depend on each other.
- A new endpoint needs at least the allowed call, a call without a session, and another user's call.
- See the check fail once before you trust it.

## When something fails

The failing line shows the request and the answer. Then look in `.run/<service>.log`, or `docker logs secure-shop-e2e-keycloak` while the stack is up. If a run was killed, `down` cleans up.

Not run in CI yet. Written to work on Windows too, but only tried on macOS so far.
