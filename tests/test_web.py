import io
import json
from datetime import date
from typing import Any, NoReturn

from pytest import MonkeyPatch

from gitrings import web
from gitrings.web import app


def test_auth_sends_a_state_and_refuses_a_callback_without_it(monkeypatch: MonkeyPatch) -> None:
    seen: dict[str, str] = {}
    app({"PATH_INFO": "/auth"}, lambda status, headers: seen.update(status=status))
    assert seen["status"] == "400 Bad Request"
    monkeypatch.setenv("GITHUB_CLIENT_ID", "c")
    app({"PATH_INFO": "/auth"}, lambda status, headers: seen.update(headers, status=status))
    state = seen["Set-Cookie"].split(";")[0].removeprefix("state=")
    assert seen["status"] == "302 Found" and f"state={state}" in seen["Location"]
    env = {"PATH_INFO": "/auth", "QUERY_STRING": "code=c&state=x", "HTTP_COOKIE": f"state={state}"}
    app(env, lambda status, headers: seen.update(status=status))
    assert seen["status"] == "400 Bad Request"


def test_story_year_is_last_year_in_january_unless_asked(monkeypatch: MonkeyPatch) -> None:
    class January(date):
        @classmethod
        def today(cls) -> "January":
            return cls(2027, 1, 5)

    ends: list[date] = []

    def fetch(login: str, token: str, end: date) -> NoReturn:
        ends.append(end)
        raise RuntimeError("NOT_FOUND")

    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setattr(web, "date", January)
    monkeypatch.setattr(web, "fetch", fetch)
    for query in ("", "year=2024", "year=2027"):
        app({"PATH_INFO": "/octocat", "QUERY_STRING": query}, lambda status, headers: None)
    assert ends == [date(2026, 12, 31), date(2024, 12, 31), date(2027, 1, 5)]


def test_story_hit_keeps_the_city_but_not_the_login(monkeypatch: MonkeyPatch) -> None:
    sent: list[Any] = []
    monkeypatch.setenv("UPSTASH_REDIS_REST_URL", "https://redis")
    monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", "t")
    monkeypatch.setattr(web, "_post", lambda url, body, headers: sent.append(body) or [{}])
    body = b'{"login": "octocat", "$referrer": "https://t.co/x"}'
    env = {"PATH_INFO": "/api/hit", "CONTENT_LENGTH": len(body), "wsgi.input": io.BytesIO(body)}
    env |= {"HTTP_X_VERCEL_IP_CITY": "S%C3%A3o%20Paulo", "HTTP_USER_AGENT": "iPhone Mobile"}
    env |= {"HTTP_X_VERCEL_IP_LATITUDE": "-23.5475", "HTTP_X_VERCEL_IP_LONGITUDE": "-46.6361"}
    app(env, lambda status, headers: None)
    seen = json.loads(sent[0][1][2])
    assert "octocat" not in sent[0][1][2]
    assert [seen[key] for key in ("city", "from", "device")] == ["São Paulo", "t.co", "phone"]
    assert sent[0][-1] == ["HINCRBY", "cities", "-23.5,-46.6", "1"]
