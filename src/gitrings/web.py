import base64
import json
import os
import re
import secrets
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import date, timedelta
from html import escape
from http.cookies import SimpleCookie
from importlib.resources import files
from time import time
from typing import Any
from urllib.error import URLError
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from gitrings import story, svg
from gitrings.github import REST, _get, fetch

LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}")
OAUTH = "https://github.com/login/oauth"


def _post(url: str, body: object, headers: dict[str, str]) -> Any:
    headers = {"Content-Type": "application/json", **headers}
    with urlopen(Request(url, json.dumps(body).encode(), headers), timeout=2) as response:
        return json.load(response)


def _redis(*commands: list[str]) -> list[Any]:
    url, token = os.environ["UPSTASH_REDIS_REST_URL"], os.environ["UPSTASH_REDIS_REST_TOKEN"]
    replies = _post(f"{url}/pipeline", commands, {"Authorization": f"Bearer {token}"})
    return [reply["result"] for reply in replies]


def app(environ: dict[str, Any], start_response: Callable[..., object]) -> list[bytes]:
    """Serves the landing page at / and anyone's year story at /<login>, cached by the CDN, and
    at /auth the signed-in user's own story with private work, read once with a revoked token."""
    login = environ["PATH_INFO"].strip("/")
    query = parse_qs(environ.get("QUERY_STRING", ""))
    client = os.environ.get("GITHUB_CLIENT_ID", "")
    missing = f"There is no GitHub user called {escape(login)}."
    status, note, page = "200 OK", "", ""
    if login == "api/hit":
        with suppress(KeyError, TypeError, ValueError, URLError, TimeoutError):
            size = min(int(environ.get("CONTENT_LENGTH") or 0), 2048)
            hit = {**json.loads(environ["wsgi.input"].read(size)), "$process_person_profile": False}
            hit |= {"$geoip_disable": True, "country": environ.get("HTTP_X_VERCEL_IP_COUNTRY", "")}
            hit["$raw_user_agent"] = environ.get("HTTP_USER_AGENT")
            if key := os.environ.get("POSTHOG_KEY"):
                host = os.environ.get("POSTHOG_HOST", "https://us.i.posthog.com")
                event = {"api_key": key, "event": "$pageview", "distinct_id": uuid4().hex}
                _post(f"{host}/i/v0/e/", event | {"properties": hit}, {})
            if LOGIN.fullmatch(str(hit.get("login", ""))):
                day, source = f"day:{date.today()}", urlsplit(str(hit.get("$referrer") or ""))
                ip = "HTTP_X_VERCEL_IP_"
                lat, lon = environ.get(f"{ip}LATITUDE"), environ.get(f"{ip}LONGITUDE")
                seen = {"t": int(time()), "city": unquote(environ.get(f"{ip}CITY", ""))}
                seen |= {"lat": lat, "lon": lon}
                seen |= {"country": hit["country"], "from": source.hostname or "direct"}
                seen["device"] = "phone" if "Mobi" in str(hit["$raw_user_agent"]) else "desktop"
                fields = [f"{key}:{seen[key]}" for key in ("country", "from", "device")]
                place = f"{float(lat):.1f},{float(lon):.1f}" if lat and lon else ""
                _redis(
                    ["INCR", "stories"],
                    ["LPUSH", "recent", json.dumps(seen)],
                    ["LTRIM", "recent", "0", "49"],
                    *(["HINCRBY", day, field, "1"] for field in ["stories", *fields]),
                    ["EXPIRE", day, "3024000"],
                    *([["HINCRBY", "cities", place, "1"]] if place else []),
                )
        start_response("204 No Content", [])
        return []
    if login == "api/live":
        live: dict[str, Any] = {"stories": 0, "recent": [], "days": [], "cities": {}}
        with suppress(KeyError, TypeError, ValueError, URLError, TimeoutError):
            days = (["HGETALL", f"day:{date.today() - timedelta(k)}"] for k in range(30))
            reads = [["GET", "stories"], ["LRANGE", "recent", "0", "49"]]
            total, recent, *found = _redis(*reads, *days, ["HGETALL", "cities"])
            live["stories"], live["recent"] = int(total or 0), [json.loads(one) for one in recent]
            *live["days"], live["cities"] = [
                dict(zip(each[::2], map(int, each[1::2]), strict=True)) for each in found
            ]
        cache = ("Cache-Control", "public, s-maxage=15, stale-while-revalidate=60")
        start_response("200 OK", [("Content-Type", "application/json"), cache])
        return [json.dumps(live).encode()]
    if login == "auth" and "state" not in query and client:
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
        today, year, rival = date.today(), query.get("year", [""])[0], query.get("vs", [""])[0]
        end = (
            min(today, date(int(year), 12, 31))
            if re.fullmatch(r"20\d\d", year)
            else date(today.year - 1, 12, 31)
            if today.month == 1
            else today
        )
        names = [login, rival] if LOGIN.fullmatch(rival) else [login]
        token, who = os.environ["GITHUB_TOKEN"], " or ".join(names)
        try:
            with ThreadPoolExecutor() as pool:
                found = list(pool.map(lambda name: fetch(name, token, end), names))
        except (RuntimeError, URLError) as error:
            if "NOT_FOUND" in str(error):
                status, note = "404 Not Found", f"There is no GitHub user called {who}."
            else:
                status, note = "503 Service Unavailable", "GitHub is busy. Try again in a minute."
        else:
            if not all(rings for _, rings in found):
                status, note = "404 Not Found", f"No rings in {end.year} for {who}."
            elif rival in names:
                trees = [(name, rings) for name, (_, rings) in zip(names, found, strict=True)]
                page = files("gitrings").joinpath("vs.html").read_text()
                page = page.replace("__SVG__", svg.forest(trees, "dark"))
                page = page.replace("__A__", login).replace("__B__", rival)
            else:
                page = story.render(*found[0])
    headers = [("Content-Type", "text/html; charset=utf-8")]
    if login == "auth":
        headers.append(("Cache-Control", "private, no-store"))
    elif status == "200 OK":
        headers.append(("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400"))
    if not page:
        count = "Year in review"
        with suppress(KeyError, TypeError, ValueError, URLError, TimeoutError):
            grown = int(_redis(["GET", "stories"])[0])
            count = f"{grown:,} {'story' if grown == 1 else 'stories'} grown"
        page = files("gitrings").joinpath("landing.html").read_text()
        page = page.replace("__NOTE__", note).replace("__COUNT__", count)
    start_response(status, headers)
    return [page.encode()]
