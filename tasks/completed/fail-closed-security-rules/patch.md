# Patch — Fail-closed security rules

## What changed
| File | Change |
|---|---|
| `backend/order-service/.../config/SecurityConfig.java` | One rule per endpoint, `confirm` and `cancel` included; digits-only ids; `anyRequest().denyAll()`; error dispatch allowed |
| `backend/product-service/.../config/SecurityConfig.java` | Public only for `GET /products` and `GET /products/{id:\d+}`; `admin` default unchanged; error dispatch allowed |
| `backend/user-service/.../config/SecurityConfig.java` | `GET`, `PUT`, `DELETE /users/me` listed; `anyRequest().denyAll()`; error dispatch allowed |
| `backend/gateway/.../config/SecurityConfig.java` | Exact public product paths in `PUBLIC_PRODUCT_READS` |
| `backend/gateway/.../config/RouteConfig.java` | Public route uses that constant; `product-write` renamed `products` and also relays `GET` with the token; `publicRoute` takes several patterns |

## Tests
New: `ErrorDispatchTest` in the three services. Extended: `OrderControllerSecurityTest`, `ProductControllerSecurityTest`, `UserControllerSecurityTest`, `GatewayRoutingTest`.

Command, per module: `./mvnw -B -ntp spotless:check verify`

| Module | Tests | Failures before the change | Failures after |
|---|---|---|---|
| order-service | 106 | 3 | 0 |
| product-service | 34 | 3 | 0 |
| user-service | 35 | 3 | 0 |
| gateway | 29 | 2 | 0 |

**Existing bugs the failing run proved, fixed here:**
- User: malformed JSON on the public register call answered `401` instead of `400`; an unexpected error there answered `401` instead of `500`.
- Product: an unexpected error on a public read answered `401` instead of `500`.
- Order: an unexpected error answered `403` instead of `500` when the token had only the read scope, because the internal `/error` forward needed `orders:write`.

## Proposed patch review
Application to the working tree approved 2026-12-30, uncommitted, so the user could review it in the IDE. No changes asked for.

## Deviations from the plan
- **Code:** none.
- **Expectation:** the plan listed Order Service's `ErrorDispatchTest.unexpectedError_withToken_returns500` as a guard that already passes. It failed before the change, for the Order bug above.

## Commits
On `fix/fail-closed-security-rules`, 2026-12-30, not pushed:

- `8849252` — fix(order): deny endpoints without a security rule (#18, #19)
- `c58c146` — fix(product): make only the two catalog reads public (#19)
- `41b0677` — fix(user): deny endpoints without a security rule (#18)
- `ae2682a` — fix(gateway): make only the two catalog reads public (#19)
