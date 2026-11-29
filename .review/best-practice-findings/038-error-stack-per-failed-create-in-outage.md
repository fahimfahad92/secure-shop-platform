# 38 — One ERROR stack trace per failed order create during a Product outage

| | |
|---|---|
| Status | Open |
| Severity | SUGGESTION |
| Rule | GEN-OBS-03 (nearest) |
| Service | order-service |

**Where:** `backend/order-service/src/main/java/com/fahim/orderservice/service/OrderService.java` (`logCreateFailed`). Found by `java-scoped-code-review diff 16` on 2026-11-29 (finding 3).

**What:** each `PRODUCT_UNAVAILABLE` or `PRODUCT_REPLY_INVALID` create logs at ERROR with the exception's full stack trace. That is what ADR-0015's logging rule and the `tx-order-create` decision ask for. Under Option B a failed create writes no row, so this log line is its only record.

**Why it matters:** during an outage every attempt adds a multi-line stack trace. Log volume then grows with traffic, other lines get lost, and an ERROR-rate alert fires once per request instead of once per outage.

**Fix direction (step 6c, observability):**
- A counter metric `orders.create.failed{reason=...}` as the record of failed creates. Alert on its rate, not on log lines.
- Log the cause's message at ERROR and the stack only at DEBUG, or once per breaker state change when #37's circuit breaker is in.
- Update ADR-0015's logging rule if the stack moves to DEBUG.

**Understand first:** logs vs metrics as the record of failures. Why an alert should fire on a rate, not on each event.

**Links:** ADR-0015 (logging rule, order create), #37, `tasks/tx-order-create`.
