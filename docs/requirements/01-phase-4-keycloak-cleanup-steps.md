# Phase 4 — Keycloak Cleanup: Manual Console Steps

**Status:** done 2026-10-03, all 8 sections. Fahim did the console steps (1–5) and the deletes (6); Claude checked them through the Admin API, did the code changes (7, commit `dab0968` on `keycloak-cleanup-phase-4`), and turned the export into realm-as-code (8: `docker/keycloak/secure-shop-realm.json`, secrets via `docker/.env`, verified on a throwaway Keycloak). Merged 2026-10-04. Kept as a record; [docs/keycloak-setup.md](../keycloak-setup.md) is the current setup guide.

> Ports and the Keycloak address in this document are the ones of that time. Today's are in [development.md](../development.md#ports).

Design rationale and the target realm table: [requirements → Phase 4 → Keycloak cleanup + identity model](01-oauth2-oidc.md).

## Before / after

| | Before (Phases 1–3) | After |
|---|---|---|
| User-facing clients | `order-service-client` (password grant, used by Postman) | `secure-shop-gateway` (real logins, Auth Code + PKCE), `secure-shop-test-client` (Postman/curl only) |
| Service accounts | `user-service-admin-client` | unchanged |
| Scopes | `orders:read`, `orders:write` on `order-service-client` | same scopes on both user-facing clients, plus `secure-shop-audience` |
| Roles | `product-admin` (per-service) | `user` (default for every user), `admin` (shared by admins) |
| `aud` claim | `account` only | `order-service`, `product-service`, `user-service`, `account` |
| Realm source of truth | `docker/keycloak-data/` (gitignored, hand-built) | committed realm export, imported on startup |

Roles are **realm roles**, not client roles. They belong to the user, not to a client. `adminuser` logs in through the same client as everyone else, and the token carries `admin` because the user holds it.

---

All steps are in Keycloak 26 at `http://localhost:8081` (`admin`/`admin`), in the **`secure-shop` realm** (realm dropdown, top left).

Sections 1–5 only **add** things, so nothing breaks while you work. Section 6 (deletes) waits until the code changes are done.

## 1. Roles

**1.1 Create the `user` role**
1. Go to **Realm roles** → **Create role**.
2. Role name: `user`. Description: `Every registered user`.
3. **Save**.

**1.2 Create the `admin` role**
1. Go to **Realm roles** → **Create role**.
2. Role name: `admin`. Description: `Shared admin role`.
3. **Save**.

**1.3 Make `user` a default role**
1. Go to **Realm settings** → **User registration** tab → **Default roles** → **Assign role**.
2. Change the filter dropdown to **Filter by realm roles**, tick `user`, and click **Assign**.

`user` is now part of `default-roles-secure-shop`. Every existing user (`testuser`, `adminuser`) inherits it, and anyone created later through `/users/register` gets it automatically.

**1.4 Give `adminuser` the admin role**
1. Go to **Users** → `adminuser` → **Role mapping** → **Assign role**.
2. Filter by realm roles, tick `admin`, and click **Assign**.

Leave `product-admin` in place for now.

## 2. Audience client scope

This puts the three service names into the token's `aud` claim.

**2.1 Create the scope**
1. Go to **Client scopes** → **Create client scope**.
2. Name: `secure-shop-audience`.
3. Type: **None**. It gets attached to clients by hand in sections 3 and 4.
4. Protocol: **OpenID Connect**.
5. **Include in token scope: Off.** This scope only adds a claim; it isn't a permission.
6. **Save**.

**2.2 Add one mapper per service**
1. On the new scope, open the **Mappers** tab → **Configure a new mapper** (or **Add mapper** → **By configuration**) → **Audience**.
2. Fill it in:

   | Field | Value |
   |---|---|
   | Name | `aud-order-service` |
   | Included Client Audience | *(empty)* |
   | Included Custom Audience | `order-service` |
   | Add to access token | **On** |
   | Add to ID token | Off |

3. **Save**.
4. Repeat for `aud-product-service` / `product-service` and `aud-user-service` / `user-service`.

## 3. Test client (replaces `order-service-client`)

**3.1 Create the client**
1. Go to **Clients** → **Create client**.
2. **General settings:**
   - Client type: OpenID Connect
   - Client ID: `secure-shop-test-client`
   - Name: `Test client - Postman/curl only`
   - Click **Next**.
3. **Capability config:**
   - Client authentication: **On**
   - Authorization: Off
   - Authentication flow: tick **only** Direct access grants. Standard flow, Implicit and Service accounts stay unticked.
   - Click **Next**.
4. **Login settings:** leave every field blank and click **Save**.

**3.2 Copy the secret**

Open the **Credentials** tab, copy the **Client secret**, and keep it for Postman.

**3.3 Attach the scopes**
1. Open the **Client scopes** tab → **Add client scope**.
2. Tick `orders:read`, `orders:write` and `secure-shop-audience`.
3. Click **Add** → choose **Default**.

## 4. Gateway client (used by Phase 4 logins)

**4.1 Create the client**
1. Go to **Clients** → **Create client**.
2. **General settings:**
   - Client ID: `secure-shop-gateway`
   - Name: `API Gateway (BFF)`
   - Click **Next**.
3. **Capability config:**
   - Client authentication: **On**
   - Authentication flow: tick **only** Standard flow.
   - PKCE Method: **S256**
   - Click **Next**.
4. **Login settings:**

   | Field | Value |
   |---|---|
   | Root URL | `http://localhost:8090` |
   | Valid redirect URIs | `http://localhost:8090/login/oauth2/code/keycloak` |
   | Valid post logout redirect URIs | `http://localhost:8090/` |
   | Web origins | *(blank)* |

5. **Save**.

Port 8090 is an assumption for the Gateway, because Order Service already uses 8080. If you pick a different port, change it here. The redirect path is Spring Security's default for OAuth2 login.

**4.2 Copy the secret**

Open **Credentials** and copy the secret. The Gateway will need it later.

**4.3 Attach the scopes**

Same as step 3.3: add `orders:read`, `orders:write` and `secure-shop-audience`, all as **Default**.

## 5. Check the tokens

**5.1 Quick check in the console**
1. Go to **Clients** → `secure-shop-test-client` → **Client scopes** → **Evaluate**.
2. Pick user `testuser` and open **Generated access token**.

**5.2 Check with curl**

```bash
curl -s -X POST http://localhost:8081/realms/secure-shop/protocol/openid-connect/token \
  -d grant_type=password -d client_id=secure-shop-test-client \
  -d client_secret=<secret> -d username=testuser -d password=<pwd>
```

**5.3 What the token should contain**

| Claim | `testuser` | `adminuser` |
|---|---|---|
| `azp` | `secure-shop-test-client` | same |
| `scope` | `... orders:read orders:write` | same |
| `aud` | `["order-service","product-service","user-service","account"]` | same |
| `realm_access.roles` | includes `user` | includes `user` **and** `admin` |

`admin` doesn't replace `user`: an admin is also a user.

If a claim is missing, check these first:
- The scope was added as **Optional** instead of **Default**.
- **Add to access token** is off on a mapper.
- You're decoding a token fetched before the change. Tokens don't update after they're issued, so fetch a new one.

**When sections 1–5 are done, tell Claude to start section 7.**

## 6. Delete the old pieces (only after section 7 is done)

1. Go to **Clients** → `order-service-client` → **Action** (top right) → **Delete**.
2. Go to **Realm roles** → `product-admin` → **Delete**. This also removes it from `adminuser`.

If you delete these earlier, Product Service admin writes and the Postman collection break until the code is switched.

## 7. Code changes (Claude does this, in `secure-shop-platform`)

- **Order Service:**
  - add `KeycloakRealmRoleConverter`, so `ROLE_*` authorities exist
  - `GET /orders/**` needs `SCOPE_orders:read` + `ROLE_user`
  - writes need `SCOPE_orders:write` + `ROLE_user`
- **Product Service:** write endpoints change from `ROLE_product-admin` to `ROLE_admin`.
- **All three services:** add an audience validator, so each rejects tokens without its own name in `aud` (401).
- **Tests:**
  - update test JWTs and authorities
  - add negative cases: `user` role without the scope → 403, scope without the `user` role → 403, wrong `aud` → 401
- **Docs:**
  - switch the README, `postman/*.md` and the Postman collection to `secure-shop-test-client` and `admin`
  - update the Postman "Get Admin Token" test from `product-admin` to `admin`
- **Check:** `order-service-client` and `product-admin` must no longer appear anywhere in the repo.

## 8. Export the realm (after section 6)

1. Go to **Realm settings** → **Action** (top right) → **Partial export**.
2. Turn on **Include groups and roles** and **Include clients**, then click **Export**.
3. Give the file to Claude.

The partial export leaves out users and masks client secrets as `**********`, which is what you want for git.

Claude then:
- commits it as `docker/keycloak/secure-shop-realm.json`
- starts Keycloak with `start-dev --import-realm`
- sets client secrets from environment variables instead of the masked values
- seeds the dev users (`testuser`, `adminuser`)
- documents the setup in the README

**Done when:** wiping `docker/keycloak-data/` and running `docker compose up` gives the same realm, and the section 5 token checks still pass.
