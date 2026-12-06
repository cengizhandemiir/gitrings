import base64
import json
import os
import re
import secrets
from collections.abc import Callable
from contextlib import suppress
from datetime import date
from html import escape
from http.cookies import SimpleCookie
from importlib.resources import files
from typing import Any
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode
from urllib.request import Request, urlopen

from gitrings import story
from gitrings.github import REST, _get, fetch

LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}")
OAUTH = "https://github.com/login/oauth"


def app(environ: dict[str, Any], start_response: Callable[..., object]) -> list[bytes]:
    """Serves the landing page at / and anyone's year story at /<login>, cached by the CDN, and
    at /auth the signed-in user's own story with private work, read once with a revoked token."""
    login = environ["PATH_INFO"].strip("/")
    query = parse_qs(environ.get("QUERY_STRING", ""))
    client = os.environ.get("GITHUB_CLIENT_ID", "")
    missing = f"There is no GitHub user called {escape(login)}."
    status, note, page = "200 OK", "", ""
    if login == "auth" and "state" not in query:
        state = secrets.token_urlsafe()
        ask = urlencode({"client_id": client, "scope": "repo read:user", "state": state})
        cookie = f"state={state}; Max-Age=600; Path=/auth; HttpOnly; Secure; SameSite=Lax"
        start_response(
            "302 Found", [("Location", f"{OAUTH}/authorize?{ask}"), ("Set-Cookie", cookie)]
        )
        return []
    if login == "auth":
        status, note = "400 Bad Request", "GitHub sign-in did not go through."
        sent = SimpleCookie(environ.get("HTTP_COOKIE", "")).get("state")
        if "code" in query and sent and query["state"] == [sent.value]:
            secret = os.environ["GITHUB_CLIENT_SECRET"]
            form = {"client_id": client, "client_secret": secret, "code": query["code"][0]}
            exchange = Request(f"{OAUTH}/access_token", urlencode(form).encode())
            exchange.add_header("Accept", "application/json")
            with suppress(KeyError, RuntimeError, URLError):
                with urlopen(exchange) as got:
                    token = json.load(got)["access_token"]
                try:
                    user = _get(token, "/user")[0]["login"]
                    page = story.render(*fetch(user, token, date.today())).replace(
                        "</head>", "<script>history.replaceState(null, '', '/auth')</script></head>"
                    )
                    status, note = "200 OK", ""
                finally:
                    basic = base64.b64encode(f"{client}:{secret}".encode()).decode()
                    revoke = Request(
                        f"{REST}/applications/{client}/token",
                        json.dumps({"access_token": token}).encode(),
                        {"Authorization": f"Basic {basic}", "User-Agent": "gitrings"},
                        method="DELETE",
                    )
                    urlopen(revoke).close()
    elif login and not LOGIN.fullmatch(login):
        status, note = "404 Not Found", missing
    elif login:
        try:
            page = story.render(*fetch(login, os.environ["GITHUB_TOKEN"], date.today()))
        except (RuntimeError, URLError) as error:
            if "NOT_FOUND" in str(error):
                status, note = "404 Not Found", missing
            else:
                status, note = "503 Service Unavailable", "GitHub is busy. Try again in a minute."
    headers = [("Content-Type", "text/html; charset=utf-8")]
    if login == "auth":
        headers.append(("Cache-Control", "private, no-store"))
    elif status == "200 OK":
        headers.append(("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400"))
    start_response(status, headers)
    landing = files("gitrings").joinpath("landing.html").read_text()
    return [(page or landing.replace("__NOTE__", note)).encode()]
