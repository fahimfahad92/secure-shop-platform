# BUG-002 — An order's timestamps change after the first answer

| | |
|---|---|
| Status | Open |
| Severity | MINOR |
| Service | order (product and user set times the same way, not checked) |
| Found | 2027-01-01, full-stack check, first run with the services in containers |
| Scheduled | Later (not critical, Fahim 2027-01-01). Step 6a at the latest: it is part of the API contract |

**Where:** `OrderService.create` uses `clock.instant()`. `Product` and `Profile` use `Instant.now()` in `@PrePersist`.

**What:** `POST /orders` answers with `createdAt: ...968071927Z`. `GET /orders/{id}` answers with `...968072Z`. Java on Linux gives nanoseconds, Postgres stores microseconds and rounds.

**Why it matters:** the same order has two different `createdAt` values. Nothing uses the value today. A client that compares the two answers, or a cache or `ETag` built from it, would see a change that didn't happen.

**Why it stayed hidden:** Java on macOS gives microseconds, so both answers match there.

**Fix direction:** cut the time to microseconds where it is created (`truncatedTo(ChronoUnit.MICROS)`, or a clock that ticks in microseconds). Same rule in all three services.

**Test:** create with a fixed clock that has nanoseconds, then read: both answers must be equal. A fixed clock makes it fail on macOS too.

**When done:** let `new_order` in `e2e/scenarios.py` return the first answer again, so that the full-stack check covers it.
