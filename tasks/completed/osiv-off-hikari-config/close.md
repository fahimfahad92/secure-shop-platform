# Close — #4 + #29: open-in-view off, explicit HikariCP config per service

## Review
I ran two review skills over commit `97b7dca`, scoped to the diff.

**`java-scoped-code-review`: 2 minor, 2 suggestions**

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | MINOR | A DB outage also answers `503` "Database busy" and logs at WARN. Hikari's `SQLTransientConnectionException` covers "can't connect" as well as "pool busy". The Javadoc says an outage stays a `500` | **Confirmed in the manual check** (below). Recorded as finding **#31**; not fixed here |
| 2 | MINOR | The handler's `500` branch is untested | Folded into #31 |
| 3 | SUGGESTION | One WARN per rejected request under saturation | Noted in #31; pool metrics come with step 6 |
| 4 | SUGGESTION | `Retry-After: 1` is shorter than the 3 s pool wait | Noted in #31 |

**`spring-api-security-review`: 1 info**

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | INFO (API4:2023, CWE-400) | Pool 10 → 5 halves the number of concurrent anonymous `GET /products` calls needed to fill it | Accepted: the 3 s timeout bounds it; #3 (pagination) and step 6 (rate limits) are the fixes. Noted in #31 |

Checked with no finding:
- the error bodies don't expose pool or SQL details
- the logs carry no user input and no secrets
- no security control was removed
- no new secrets were added

## Manual check
Run on 2026-11-14 against the full local stack: `docker compose up -d` for Postgres and Keycloak, then each service started from its jar with `java -jar`, using the secrets from `docker/.env`.

| Check | Result |
|---|---|
| `GET /products` (public) | `200` |
| `GET /orders` with a `testuser` token | `200` |
| `GET /users/me` with a `testuser` token | `404`: the query ran; `testuser` has no profile row |
| Startup log, each service | `<service>-pool - Start completed`, 0 `open-in-view` WARNs, 0 leak WARNs, 0 ERRORs |
| Postgres container stopped, then `GET /products` | `503`, `Retry-After: 1`, `"Database busy, try again"` after 3.08 s; log WARN `No database connection free within the pool timeout: Connection refused: getsockopt`. This confirms code review Finding 1 |

**Shutdown:**
- The 3 JVMs were killed by PID (found from their ports), and `docker compose down` was run.
- Afterwards there were no containers, no `java.exe`, and nothing listening on 5432, 8080, 8082 or 8083.
- 8081 was still held by `wslrelay.exe`, Docker Desktop's WSL port relay. I didn't start it and left it alone.
- The data folders (`docker/postgres-data`, `keycloak-data`) are bind mounts and are kept.

## Docs updated
All in `secure-shop-platform`, not committed yet:

| File | Change |
|---|---|
| `.review/best-practice-findings/README.md` | **New `Status` column** in the table: `Open` everywhere, `Done 2026-11-14 (97b7dca)` for #4 and #29. Sections kept, each with a `**Status:**` line (commit, tests, task). The header rule and the workflow line now say "mark Done", not "delete". Suggested order now has 4 + 29 done first, before 30. #30 fix step 5 notes that the check is in place. The "When done" lines of #28 and #30 say "mark it Done". **#31 added** (row + section) |
| `docs/development.md` | New `## Database connections` section: the 6 settings with value and reason, how to read a leak WARN, the 503 and 500 behaviour, and a pointer to #31 |
| `docs/threat-model/stride/order-service.md` | T18: Control today extended (OSIV off, pool 5, 3 s → `503`, `PoolTimeoutTest`, leak detection). Threat text says 5 concurrent orders. Gap unchanged |
| `docs/threat-model/changelog.md` | 2026-11-14 entry: T18 control extended, still `Open`, not re-scored |
| `docs/threat-model/README.md` | "Model reflects code at" → `review-findings` @ `97b7dca` |

Risk register: T18 row unchanged (`Open`, step 2, finding #2). The fix that closes it is `tx-order-create`.

Also updated, in `Interview-Preparation`:
- `project-ideas/README.md`: the "Last updated" line
- the `task-workflow` skill, both copies: step 4 "Close the source" now marks a finding Done instead of deleting it (Fahim, 2026-11-14)

## Commit
`3c5ab3a` — docs: record DB connection settings, mark findings #4 and #29 done (5 files). Not pushed.

## Source closed
Findings #4 and #29 are marked `Done 2026-11-14 (97b7dca)` in the table, and each has a `**Status:**` line. Their sections are kept, per Fahim on 2026-11-14.

## Follow-ups
- **#31** in `.review/best-practice-findings/README.md`: split "outage" from "busy" in the handler (ERROR + "Database unavailable"), fix the Javadoc, and test the `500` branch.
- **`tx-00-adr-no-transactional`** is unblocked once this task is done. ADR-0015 can cite `open-in-view=false` as its precondition and the 2 s leak detection as its check.
