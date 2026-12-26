# 03 — Service-to-Service (M2M) Communication Security — Requirements

## Goals

Retrofit real `client_credentials` M2M authentication onto the Order Service → Product Service call in `secure-shop-platform`, which project #01 deliberately left as a trusted, unauthenticated internal call — this idea is where that gets closed properly. Covers the Client Credentials pattern, zero trust and scope pinning.

**Out of scope (already decided, don't force-fit):** mTLS, Vault/AWS Secrets Manager, OPA, Kafka/messaging security, service mesh — none of these match `secure-shop-platform`'s shape. Client Credentials via Keycloak is the only mechanism used here.

## Scope Note — Read the Existing Call First

Project #01's Order→Product call is a **read**: validate the product exists, snapshot its price. That endpoint (`GET /products/{id}`) is *already public* by design (project #01 §Architecture) — anyone can call it with zero auth. Securing that specific call with an M2M token doesn't add access control (the resource was never gated), it only adds **identity/audit value**: distinguishing "this came from Order Service" from "this came from an anonymous browser" in logs, and demonstrating the pattern properly.

**The real access-control test (small scope addition to Product Service, flagged explicitly — not silently expanding #01):** add a `POST /products/{id}/reserve-stock` endpoint on Product Service that decrements stock when an order is placed. Unlike the read, this is a **write** that must never be public — no end user or browser should ever reach it, only Order Service, only with a valid M2M token. This is the endpoint that actually needs the auth this idea builds.

## Phased Build Plan

### Phase 1 — Keycloak Client Registration

- Register Order Service as a Keycloak client with `client_credentials` grant, scoped `products:read products:write-internal`
- Register Product Service to validate that token — audience check ensures a token minted for a *different* service can't be replayed here

### Phase 2 — Secure the Existing Read Call

- Order Service fetches an M2M token from Keycloak (cached, re-fetched on expiry — Spring Security handles this via `OAuth2AuthorizedClientManager`) and attaches it to the existing `GET /products/{id}` call
- Product Service logs the caller identity (service vs anonymous) from the token when present, but the endpoint stays public either way — no behavior change, just an audit trail

### Phase 3 — Add and Secure the Stock Reservation Endpoint

- New `POST /products/{id}/reserve-stock` on Product Service, requiring `SCOPE_products:write-internal` — `@PreAuthorize` or equivalent, rejects anything without a valid M2M token
- Order Service calls it when an order is placed (after Phase 2's read confirms the product exists and price)
- **Compensation (added 2026-11-29, from `tx-order-create`):** since PR #16 the order row is inserted only after the Product call (ADR-0015, order create). If the reservation succeeds and the order `INSERT` then fails, stock is held with no order. Decide in this step: a release call (compensation), a reservation that expires unless confirmed, or an outbox. This is ADR-0015's "two rows atomically" revisit trigger; see T16 in the risk register
- This endpoint is **never** routed through the Gateway — Order Service calls Product Service directly, consistent with #01's architecture (the Gateway only fronts the browser-facing surface)

### Phase 4 — Scope Pinning + Tests

- Confirm Order Service's M2M token audience is `product-service` only — a token minted for Order↔Product is rejected if somehow presented to User Service (lateral-movement prevention)
- Integration tests: valid M2M token + correct scope → 200; no token on `/reserve-stock` → 401; valid token but missing `products:write-internal` scope → 403

### Phase 5 — Depth (stretch)

- Token Exchange (RFC 8693) instead of a static M2M client, if you want to explore the pattern where Order Service exchanges a piece of the *user's* token for a service-scoped one, rather than using a pure service identity — not necessary here since Phase 3's call has no user context to propagate, but worth understanding the distinction hands-on
- Distributed audit logging (`@Audited` aspect) on the M2M call, correlated by trace id — ties back to the pattern already noted for #01's Phase 7 hardening stretch

## Future (not in scope now)

When a Payment Service is introduced later (per #01's Goals — Future note), Order Service → Payment Service is a second, arguably more important M2M call — same `client_credentials` pattern applies directly once that service exists.

## ADRs

Per the [ADR convention](../adr/README.md#when-to-write-one), in `docs/adr/`:

| Phase | ADR | Category |
|---|---|---|
| 1–2 | Service-to-service authentication: Client Credentials via Keycloak vs Token Exchange (RFC 8693) vs mTLS vs network trust. **Supersedes** step 1's "Order → Product unauthenticated in v1" ADR | security |
| 3 | `reserve-stock` is internal only: reachable service-to-service, never routed through the Gateway, scope `products:write-internal` | security |
| 3 | Idempotency for the stock reservation write (idempotency key vs order-id dedup), so step 6's retry policy can safely retry it — or explicitly can't | architecture |
| 5 | Only if done: Token Exchange for user-context propagation, and why/where it beats pure service identity | security |

## Definition of Done

- ADRs: every row above that applies is written (Accepted), or struck with a one-line reason; the v1 "unauthenticated call" ADR is marked `Superseded by NNNN`
- Threat model updated (see [Threat Model Convention](../threat-model/README.md#maintaining-the-model)): this step's threats `Mitigated`/`Verified` or moved with a reason, new elements/flows/threats added, changelog entry written

- Order Service successfully calls Product Service's read endpoint with a valid M2M token (audit-logged, not access-gated)
- `POST /products/{id}/reserve-stock` exists, requires a valid M2M token with the correct scope, is unreachable without one, and is never exposed through the Gateway
- Audience/scope pinning confirmed: an Order↔Product token is rejected by User Service
- Integration tests cover the three cases in Phase 4

## References

- [01 — OAuth2 and OIDC](01-oauth2-oidc.md) — the existing Order → Product call this step secures
- [RFC 6749 §4.4 — Client Credentials Grant](https://datatracker.ietf.org/doc/html/rfc6749#section-4.4)
