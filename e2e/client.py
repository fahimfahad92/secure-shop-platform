"""A small HTTP client that behaves like a browser where it matters: cookies, no hidden redirects."""

import base64
import html
import http.cookiejar
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from stack import GATEWAY, KEYCLOAK, REALM


class Response:
    def __init__(self, method, url, status, headers, body):
        self.method, self.url, self.status = method, url, status
        self.headers, self.text = headers, body

    @property
    def json(self):
        return json.loads(self.text)

    @property
    def location(self):
        return urllib.parse.urljoin(self.url, self.headers.get("Location", ""))

    def __str__(self):
        return f"{self.method} {self.url} -> {self.status} {self.text[:200]}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Browser:
    """One browser profile: a cookie jar, and the CSRF header on writes to the Gateway."""

    def __init__(self):
        # Keycloak marks its cookies Secure. Browsers still send those to http://localhost.
        policy = http.cookiejar.DefaultCookiePolicy(secure_protocols=("http", "https"))
        self.jar = http.cookiejar.CookieJar(policy)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect, urllib.request.HTTPCookieProcessor(self.jar)
        )

    def cookie(self, name):
        return next((c for c in self.jar if c.name == name), None)

    def request(self, method, url, body=None, form=None, token=None, csrf=True, raw=None):
        if url.startswith("/"):
            url = GATEWAY + url
        headers, data = {"Accept": "application/json, text/html"}, None
        if body is not None or raw is not None:
            headers["Content-Type"] = "application/json"
            data = (raw if raw is not None else json.dumps(body)).encode()
        elif form is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            data = urllib.parse.urlencode(form).encode()
        if token:
            headers["Authorization"] = "Bearer " + token
        if csrf and method != "GET" and url.startswith(GATEWAY):
            if self.cookie("XSRF-TOKEN") is None:
                self.request("GET", "/")
            headers["X-XSRF-TOKEN"] = self.cookie("XSRF-TOKEN").value
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            reply = self.opener.open(request, timeout=20)
        except urllib.error.HTTPError as error:
            reply = error
        with reply:
            return Response(method, url, reply.status, reply.headers, reply.read().decode("utf-8", "replace"))

    def get(self, url, **options):
        return self.request("GET", url, **options)

    def post(self, url, body=None, **options):
        return self.request("POST", url, body, **options)

    def put(self, url, body=None, **options):
        return self.request("PUT", url, body, **options)

    def delete(self, url, **options):
        return self.request("DELETE", url, **options)

    def dev_login(self, username, password):
        return self.post("/auth/dev-login", {"username": username, "password": password})

    def open_login_form(self):
        """Starts a browser login. Returns the redirect to Keycloak and the page it leads to."""
        redirect = self.get("/oauth2/authorization/keycloak")
        return redirect, self.get(redirect.location)

    def submit_login_form(self, page, username, password):
        action = re.search(r'<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"', page.text)
        if action is None:
            raise AssertionError("Keycloak did not show its login form: " + str(page))
        return self.post(html.unescape(action.group(1)), form={"username": username, "password": password})


def access_token(client_id, secret, **grant):
    form = {"client_id": client_id, "client_secret": secret, **grant}
    reply = Browser().post(REALM + "/protocol/openid-connect/token", form=form)
    if reply.status != 200:
        raise AssertionError("No token from Keycloak: " + str(reply))
    return reply.json["access_token"]


def claims(token):
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


class KeycloakAdmin:
    """Keycloak's admin API, for what a user can't do: change token lifetimes, end a session."""

    def __init__(self):
        self.http = Browser()
        form = {"client_id": "admin-cli", "grant_type": "password", "username": "admin", "password": "admin"}
        reply = self.http.post(KEYCLOAK + "/realms/master/protocol/openid-connect/token", form=form)
        self.token = reply.json["access_token"]
        self.realm = KEYCLOAK + "/admin/realms/secure-shop"

    def set_access_token_lifespan(self, seconds):
        reply = self.http.put(self.realm, {"accessTokenLifespan": seconds}, token=self.token)
        if reply.status != 204:
            raise AssertionError("Could not change the token lifetime: " + str(reply))

    def access_token_lifespan(self):
        return self.http.get(self.realm, token=self.token).json["accessTokenLifespan"]

    def end_sessions_of(self, sub):
        reply = self.http.post(f"{self.realm}/users/{sub}/logout", token=self.token)
        if reply.status != 204:
            raise AssertionError("Could not end the user's sessions: " + str(reply))
