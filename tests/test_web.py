from datetime import date
from typing import NoReturn

from pytest import MonkeyPatch

from gitrings import web
from gitrings.web import app


def test_auth_sends_a_state_and_refuses_a_callback_without_it() -> None:
    seen: dict[str, str] = {}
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
