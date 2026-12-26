# 37 — Product calls hold a request thread up to 5 s, with no circuit breaker

| | |
|---|---|
| Status | Open |
| Severity | SUGGESTION |
| Rule | SB-IO-08, SB-IO-09 |
| Service | order-service |

**Where:** `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java`. `create`, `update` and, since PR #16, `confirm` each call `ProductClient.fetchProduct`, with connect timeout 2 s and read timeout 3 s (`application.properties`, `product-service.*-timeout-ms`). Found by `java-scoped-code-review diff 16` on 2026-11-29 (finding 2).

**What:** none of these calls holds a DB connection any more (T18 fixed in PR #16). Each still holds a Tomcat request thread for up to 5 s while Product Service is slow. There is no circuit breaker or bulkhead, so every request keeps waiting the full timeout during an outage.

**Why it matters:** 200 Tomcat threads (the default) divided by 5 s comes to about **40 Product-dependent requests per second** before the threads run out. Then every Order Service endpoint queues, including `GET /orders`, which doesn't need Product at all. PR #16 added confirm to the paths that call Product, so this exposure is a little wider.

**Fix direction (step 6c, resilience):**
- A Resilience4j circuit breaker on `ProductClient`, which fails fast with `503` once Product is clearly down.
- Optionally a bulkhead that caps concurrent Product calls (e.g. 20), so the other endpoints keep threads.
- Size the timeouts against the thread pool (SB-IO-09).
- Prove it with Toxiproxy, as planned for #01 step 6c.

**Understand first:** threads ÷ timeout as a capacity ceiling. Breaker states (closed, open, half-open). Why a bulkhead protects the endpoints that don't call the dependency.

**Links:** T18, #2, #9 (timeouts on the Gateway's dev-login client), `tasks/tx-order-create`, [`docs/requirements/01-oauth2-oidc.md`](../../docs/requirements/01-oauth2-oidc.md) → step 6c.
