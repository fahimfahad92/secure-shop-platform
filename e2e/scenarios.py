"""What the full-stack check proves. Each scenario makes its own users, products and orders."""

import sys
import traceback
import urllib.parse
import uuid

import stack
from client import Browser, KeycloakAdmin, access_token, claims
from stack import GATEWAY, KEYCLOAK, ORDER, PRODUCT, USER

PASSWORD = "e2e-password-1"


class Checks:
    def __init__(self):
        self.passed, self.failures, self.known = 0, [], []

    def that(self, condition, what, detail=""):
        if condition:
            self.passed += 1
            print("  ok    " + what)
        else:
            self.failures.append(what)
            print("  FAIL  " + what + (f"\n        {detail}" if detail else ""))
        return condition

    def status(self, reply, expected, what):
        return self.that(reply.status == expected, f"{what}: {expected}", f"got {reply}")

    def known_issue(self, bug, reply, wrong, right, what):
        """A check that fails because of an open bug in .review/issues/. Remove it with the fix."""
        if reply.status == wrong:
            self.known.append(f"{bug}: {what}: {wrong} instead of {right}")
            print("  KNOWN " + self.known[-1])
        else:
            self.that(False, f"{what}: no longer {wrong}", f"{bug} looks fixed: use check.status(..., {right}, ...). Got {reply}")

    def equal(self, actual, expected, what):
        return self.that(actual == expected, what, f"expected {expected!r}, got {actual!r}")


# --- helpers -------------------------------------------------------------------------------------


def new_user():
    """Registers a user through the Gateway and logs them in. Returns their browser and username."""
    name = "e2e-" + uuid.uuid4().hex[:12]
    browser = Browser()
    body = {"username": name, "email": name + "@example.com", "password": PASSWORD, "fullName": "E2E User"}
    _must(browser.post("/users/register", body), 201)
    _must(browser.dev_login(name, PASSWORD), 200)
    return browser, name


def admin():
    browser = Browser()
    _must(browser.dev_login("adminuser", "test"), 200)
    return browser


def new_product(browser, price=10.00, stock=5):
    body = {"name": "E2E product", "description": "made by e2e", "price": price, "stock": stock}
    return _must(browser.post("/products", body), 201).json["id"]


def new_order(browser, product, quantity=2):
    order = _must(browser.post("/orders", {"productId": product, "quantity": quantity}), 201).json
    # Read it back: the first answer has more precise timestamps than the stored order (BUG-002).
    return _must(browser.get(f"/orders/{order['id']}"), 200).json


def user_token(username="testuser", password="test"):
    secret = stack.load_state()["secrets"]["KEYCLOAK_TEST_CLIENT_SECRET"]
    return access_token("secure-shop-test-client", secret, grant_type="password", username=username, password=password)


def _must(reply, status):
    """For setup steps: without this one, the rest of the scenario means nothing."""
    if reply.status != status:
        raise AssertionError(f"setup expected {status}, got {reply}")
    return reply


# --- scenarios -----------------------------------------------------------------------------------


def closed_ports(check):
    """Only the Gateway and Keycloak can be opened, only from this computer, and dev login is off (T40)"""
    expected = {("127.0.0.1", 8080), ("127.0.0.1", 9090)}
    check.equal(stack.published_ports(), expected, "published: 8080 and 9090, on 127.0.0.1")
    for port, name in stack.PORTS.items():
        is_open = port in (8080, 9090)
        check.equal(stack.port_open(port), is_open, f"{name} on this computer: {'open' if is_open else 'closed'}")
    address = stack.network_address()
    if address is None:
        print("  --    not on a network, so the network address was not tried")
    else:
        reachable = [name for port, name in stack.PORTS.items() if stack.port_open(port, address)]
        check.equal(reachable, [], "nothing answers on the network address")

    postgres = stack.address_of("postgres")
    check.that(stack.can_connect("order-service", postgres, 5432), "Order Service reaches Postgres")
    check.that(stack.can_connect("gateway", "order-service", 8081), "the Gateway reaches Order Service")
    for service in ("gateway", "keycloak"):
        check.that(not stack.can_connect(service, postgres, 5432), f"{service} can't reach Postgres")

    check.status(Browser().dev_login("testuser", "test"), 404, "dev login")


def public_access(check):
    """Without a session only the two catalog reads are open"""
    product = new_product(admin())
    visitor = Browser()
    check.status(visitor.get("/products"), 200, "catalog list")
    check.status(visitor.get(f"/products/{product}"), 200, "one product")
    check.status(visitor.get("/products/999999999"), 404, "unknown product")
    for path in ("/auth/me", "/orders", "/orders/1", "/users/me", "/products/stats", "/products/abc", "/unlisted"):
        check.status(visitor.get(path), 401, f"GET {path} without a session")
    check.status(visitor.post("/orders", {"productId": product, "quantity": 1}), 401, "POST /orders without a session")
    reply = visitor.get("/orders", token=user_token())
    check.status(reply, 401, "the Gateway takes a session, not a bearer token")


def browser_login(check):
    """Real login through Keycloak's form (Authorization Code + PKCE), then logout"""
    browser = Browser()
    redirect, page = browser.open_login_form()
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(redirect.location).query)
    check.that(redirect.status == 302 and redirect.location.startswith(KEYCLOAK), "login redirects to Keycloak", redirect)
    check.equal(query.get("code_challenge_method"), ["S256"], "the redirect uses PKCE with S256")
    before = browser.cookie("JSESSIONID").value

    page = browser.submit_login_form(page, "testuser", "wrong-password")
    check.that(page.status == 200 and "kc-form-login" in page.text, "a wrong password shows the form again", page)
    check.status(browser.get("/auth/me"), 401, "no session after a wrong password")

    callback = browser.submit_login_form(page, "testuser", "test")
    check.that(callback.location.startswith(GATEWAY + "/login/oauth2/code/keycloak"), "Keycloak sends the browser back", callback)
    done = browser.get(callback.location)
    check.equal((done.status, done.location), (302, GATEWAY + "/auth/me"), "the Gateway accepts the code")

    me = browser.get("/auth/me")
    check.status(me, 200, "GET /auth/me after login")
    check.equal(me.json["username"], "testuser", "logged in as testuser")
    check.that("user" in me.json["roles"] and "admin" not in me.json["roles"], "roles: user, not admin", me)
    check.that("eyJ" not in me.text, "no token in the response")
    session = browser.cookie("JSESSIONID")
    check.that(session.value != before, "the session id changes at login")
    check.that(session.has_nonstandard_attr("HttpOnly"), "the session cookie is HttpOnly")
    check.status(browser.get("/orders"), 200, "the session reaches Order Service")
    check.status(Browser().get(callback.location), 401, "the callback can't be replayed from another browser")

    check.status(browser.post("/logout", csrf=False), 403, "logout without a CSRF token")
    logout = browser.post("/logout")
    check.that(logout.status == 302 and logout.location.startswith(KEYCLOAK), "logout continues at Keycloak", logout)
    end = browser.get(logout.location)
    check.equal((end.status, end.location), (302, GATEWAY + "/"), "Keycloak returns to the landing page")
    check.status(browser.get("/auth/me"), 401, "no session after logout")
    _, page = browser.open_login_form()
    check.that("kc-form-login" in page.text, "the next login asks for the password again", page)


def dev_login(check):
    """Dev login, CSRF on writes, logout"""
    browser = Browser()
    check.status(browser.dev_login("testuser", "wrong-password"), 401, "wrong password")
    check.status(browser.dev_login("testuser", "test"), 200, "right password")
    order = {"productId": 1, "quantity": 1}
    check.status(browser.post("/orders", order, csrf=False), 403, "a write without a CSRF token")
    check.status(browser.post("/logout", csrf=False), 403, "logout without a CSRF token")
    check.status(browser.get("/auth/me"), 200, "still logged in")
    check.status(browser.post("/logout"), 204, "logout")
    check.status(browser.get("/auth/me"), 401, "no session after logout")


def registration(check):
    """Register, log in, read and change the profile, delete the account"""
    visitor = Browser()
    name = "e2e-" + uuid.uuid4().hex[:12]
    body = {"username": name, "email": name + "@example.com", "password": PASSWORD, "fullName": "Before"}
    check.status(visitor.post("/users/register", raw="{not json"), 400, "malformed JSON")
    check.status(visitor.post("/users/register", {**body, "password": "short"}), 400, "password too short")
    created = visitor.post("/users/register", body)
    check.status(created, 201, "register")
    check.that(PASSWORD not in created.text, "the response has no password")
    check.status(visitor.post("/users/register", body), 409, "the same username again")

    check.status(visitor.dev_login(name, PASSWORD), 200, "log in as the new user")
    me = visitor.get("/users/me")
    check.status(me, 200, "GET /users/me")
    check.equal((me.json["username"], me.json["fullName"]), (name, "Before"), "the profile is the new user's")
    changed = visitor.put("/users/me", {"fullName": "After", "username": "someone-else"})
    check.status(changed, 200, "PUT /users/me")
    check.equal((changed.json["username"], changed.json["fullName"]), (name, "After"), "the name changes, the username doesn't")
    check.status(visitor.delete("/users/me"), 204, "DELETE /users/me")
    check.status(Browser().dev_login(name, PASSWORD), 401, "the deleted user can't log in")


def catalog_admin(check):
    """Only an admin changes the catalog"""
    boss, (shopper, _) = admin(), new_user()
    body = {"name": "Keyboard", "description": "e2e", "price": 49.99, "stock": 3}
    created = boss.post("/products", body)
    check.status(created, 201, "admin creates a product")
    path = f"/products/{created.json['id']}"
    check.status(boss.post("/products", {**body, "price": 0}), 400, "a price of 0")
    check.status(shopper.post("/products", body), 403, "user creates a product")
    check.status(shopper.put(path, {**body, "price": 1}), 403, "user changes a product")
    check.status(shopper.delete(path), 403, "user deletes a product")
    check.equal(Browser().get(path).json["price"], 49.99, "the price is unchanged")
    check.status(boss.put(path, {**body, "price": 59.99}), 200, "admin changes the price")
    check.equal(Browser().get(path).json["price"], 59.99, "visitors see the new price")
    check.status(boss.delete(path), 204, "admin deletes the product")
    check.status(Browser().get(path), 404, "the product is gone")


def order_lifecycle(check):
    """Place, change, confirm, cancel and delete orders, and what each state refuses"""
    boss, (shopper, _) = admin(), new_user()
    product = new_product(boss, price=10.00, stock=5)

    order = new_order(shopper, product, 2)
    path = f"/orders/{order['id']}"
    check.equal((order["status"], order["unitPrice"], order["totalPrice"]), ("PENDING", 10.0, 20.0), "priced from the catalog, PENDING")
    priced = {"productId": product, "quantity": 1, "unitPrice": 0.01}
    check.status(shopper.post("/orders", priced), 400, "an order with its own price")
    check.status(shopper.post("/orders", {"productId": product, "quantity": 0}), 400, "quantity 0")
    check.status(shopper.post("/orders", {"productId": 999999999, "quantity": 1}), 400, "unknown product")
    check.status(shopper.post("/orders", {"productId": product, "quantity": 6}), 409, "more than the stock")
    check.equal([o["id"] for o in shopper.get("/orders").json], [order["id"]], "refused orders are not stored")

    new_price = {"name": "E2E product", "price": 99.00, "stock": 5}
    _must(boss.put(f"/products/{product}", new_price), 200)
    changed = shopper.put(path, {"quantity": 3})
    check.status(changed, 200, "change the quantity")
    check.equal((changed.json["unitPrice"], changed.json["totalPrice"]), (10.0, 30.0), "the price stays the one at order time")
    check.status(shopper.put(path, {"quantity": 6}), 409, "change to more than the stock")
    check.status(shopper.put(path, {"quantity": 1, "status": "CONFIRMED"}), 400, "set the status with PUT")

    check.equal(shopper.post(path + "/confirm").json.get("status"), "CONFIRMED", "confirm")
    check.status(shopper.post(path + "/confirm"), 200, "confirm again")
    check.status(shopper.put(path, {"quantity": 1}), 409, "change a confirmed order")
    check.equal(shopper.post(path + "/cancel").json.get("status"), "CANCELLED", "cancel within the window")
    check.status(shopper.post(path + "/confirm"), 409, "confirm a cancelled order")
    check.status(shopper.delete(path), 204, "delete")
    check.status(shopper.get(path), 404, "the order is gone")

    doomed = new_order(shopper, product, 1)["id"]
    _must(boss.delete(f"/products/{product}"), 204)
    check.status(shopper.post(f"/orders/{doomed}/confirm"), 409, "confirm after the product was removed")
    rejected = shopper.get(f"/orders/{doomed}").json
    check.equal(rejected["status"], "REJECTED", "the order is REJECTED")
    check.that((rejected["failureReason"] or "").startswith("PRODUCT_REMOVED"), "with the reason PRODUCT_REMOVED", rejected)


def ownership(check):
    """Another user's order looks like one that doesn't exist"""
    (owner, _), (other, _) = new_user(), new_user()
    order = new_order(owner, new_product(admin()))
    path = f"/orders/{order['id']}"
    check.status(other.get(path), 404, "read")
    check.status(other.put(path, {"quantity": 1}), 404, "change")
    check.status(other.post(path + "/confirm"), 404, "confirm")
    check.status(other.post(path + "/cancel"), 404, "cancel")
    check.status(other.delete(path), 404, "delete")
    check.status(admin().get(path), 404, "read as admin")
    check.equal(other.get("/orders").json, [], "the other user's list is empty")
    check.equal(owner.get(path).json, order, "the owner's order is unchanged")


def fail_closed(check):
    """A path without a security rule is refused, through the Gateway and directly (#18, #19)"""
    shopper, _ = new_user()
    boss, token = admin(), user_token()
    direct = Browser()
    for path in ("/orders/all", "/orders/7/history", "/orders/abc", "/users/all", "/products/stats", "/unlisted"):
        check.status(shopper.get(path), 403, f"GET {path} with a session")
    check.status(shopper.post("/orders/7/refund"), 403, "POST /orders/7/refund with a session")
    check.status(shopper.request("PATCH", "/orders/7"), 403, "PATCH /orders/7 with a session")
    for base, path in ((ORDER, "/orders/all"), (ORDER, "/unlisted"), (USER, "/users/all"), (PRODUCT, "/products/stats")):
        check.status(direct.get(base + path, token=token), 403, f"GET {path} directly, with a token")
        check.status(direct.get(base + path), 401, f"GET {path} directly, without a token")
    for base in (ORDER, PRODUCT, USER):
        check.status(direct.get(base + "/error"), 401, f"GET {base}/error directly")
    reply = boss.get("/products/stats")
    check.that(reply.status in (400, 404), "admin passes the rule, then finds no such product", reply)


def service_tokens(check):
    """Each service checks the token itself: signature and audience"""
    direct, token = Browser(), user_token()
    owned = ((ORDER, "/orders"), (USER, "/users/me"))
    payload = claims(token)
    check.that({"order-service", "product-service", "user-service"} <= set(payload["aud"]), "a user token names all three services", payload["aud"])
    check.status(direct.get(ORDER + "/orders", token=token), 200, "Order Service takes a real token directly")

    head, body, signature = token.split(".")
    flipped = "A" if signature[0] != "A" else "B"
    forged = ".".join((head, body, flipped + signature[1:]))
    secret = stack.load_state()["secrets"]["KEYCLOAK_ADMIN_CLIENT_SECRET"]
    wrong_audience = access_token("user-service-admin-client", secret, grant_type="client_credentials")
    for base, path in owned:
        check.status(direct.get(base + path), 401, f"{path} without a token")
        check.status(direct.get(base + path, token=forged), 401, f"{path} with a changed signature")
        check.status(direct.get(base + path, token=wrong_audience), 401, f"{path} with a token for another audience")
    new = {"name": "x", "price": 1, "stock": 1}
    check.status(direct.post(PRODUCT + "/products", new), 401, "POST /products without a token")
    check.status(direct.post(PRODUCT + "/products", new, token=token), 403, "POST /products without the admin role")
    check.status(direct.post(PRODUCT + "/products", new, token=wrong_audience), 401, "POST /products with a token for another audience")


def token_refresh(check):
    """The Gateway refreshes an expiring access token, and asks for a new login when it can't"""
    keycloak = KeycloakAdmin()
    normal = keycloak.access_token_lifespan()
    try:
        # The Gateway refreshes a token with under 60 s left, so with 5 s every call refreshes.
        keycloak.set_access_token_lifespan(5)
        shopper, _ = new_user()
        check.status(shopper.get("/orders"), 200, "first call")
        check.status(shopper.get("/orders"), 200, "second call, with the refreshed session")
        keycloak.end_sessions_of(shopper.get("/auth/me").json["sub"])
        check.known_issue("BUG-001", shopper.get("/orders"), 500, 401, "after Keycloak ended the session")
    finally:
        keycloak.set_access_token_lifespan(normal)
    check.equal(keycloak.access_token_lifespan(), normal, "the token lifetime is restored")


def product_outage(check):
    """Product Service stops: no new orders, existing ones stay readable, nothing is half-written"""
    shopper, _ = new_user()
    product = new_product(admin())
    order = new_order(shopper, product)
    path = f"/orders/{order['id']}"
    stack.stop_service("product-service")
    try:
        check.status(shopper.post("/orders", {"productId": product, "quantity": 1}), 503, "place an order")
        check.status(shopper.post(path + "/confirm"), 503, "confirm an order")
        check.equal(shopper.get("/orders").json, [order], "the list shows only the old order, still PENDING")
        check.status(shopper.post(path + "/cancel"), 200, "cancel needs no Product Service")
    finally:
        stack.start_service("product-service")
    check.status(shopper.post("/orders", {"productId": product, "quantity": 1}), 201, "place an order once it is back")


def logs(check):
    """The logs of this run show no leaked connection, token or password (always runs last)"""
    secrets = list(stack.load_state()["secrets"].values())
    for name in stack.SERVICES:
        text = stack.log_of(name)
        check.that("Started " in text, f"{name}: the log was read")
        check.that("Connection leak detection triggered" not in text, f"{name}: no connection held over 2 s")
        check.that("eyJ" not in text, f"{name}: no token in the log")
        check.that(not any(s in text for s in secrets + [PASSWORD]), f"{name}: no secret or password in the log")
        check.that("ORPHANED KEYCLOAK USER" not in text, f"{name}: no orphaned Keycloak user")


# In the setup people start: internal ports closed, no dev login.
IN_DEFAULT = [
    closed_ports,
    browser_login,
]
# With docker-compose.debug.yml on top: dev login, and services called directly.
IN_DEBUG = [
    public_access,
    dev_login,
    registration,
    catalog_admin,
    order_lifecycle,
    ownership,
    fail_closed,
    service_tokens,
    token_refresh,
    product_outage,
    logs,
]
ALL = IN_DEFAULT + IN_DEBUG


def run(names):
    known = {scenario.__name__: scenario for scenario in ALL}
    unknown = [name for name in names if name not in known]
    if unknown:
        raise stack.StackError(f"Unknown scenario: {', '.join(unknown)}. See: python3 e2e/run.py list")
    stack.load_state()
    check = Checks()
    for scenario in [s for s in ALL if not names or s.__name__ in names]:
        stack.use(stack.DEFAULT if scenario in IN_DEFAULT else stack.DEBUG)
        print(f"\n{scenario.__name__}: {scenario.__doc__}", flush=True)
        before = check.passed + len(check.failures) + len(check.known)
        try:
            scenario(check)
        except Exception as error:  # one broken scenario must not hide the others
            traceback.print_exc(file=sys.stdout)
            check.that(False, f"{scenario.__name__} stopped early", error)
        if check.passed + len(check.failures) + len(check.known) == before:
            check.that(False, f"{scenario.__name__} checked nothing")
    print(f"\n{check.passed} passed, {len(check.failures)} failed, {len(check.known)} known issues")
    for issue in check.known:
        print("  KNOWN " + issue)
    for failure in check.failures:
        print("  FAIL  " + failure)
    return 1 if check.failures else 0
