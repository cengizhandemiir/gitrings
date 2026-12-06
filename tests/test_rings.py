import io
from datetime import date
from urllib.error import URLError

import pytest

from gitrings import github, gitlab, web
from gitrings.rings import Profile, Ring, boundaries, widths
from gitrings.story import summarize
from gitrings.svg import forest, render

RINGS = [Ring(2024, (0,) * 366), Ring(2025, (3,) * 365), Ring(2026, (5,) * 100)]


def test_ring_geometry() -> None:
    sizes = widths(RINGS, span=100, min_width=5)
    assert sizes[0] == 5 and sum(sizes) == pytest.approx(100)
    edges = boundaries(RINGS, pith=5, span=100, min_width=5, samples=360)
    assert len({round(b - a, 6) for a, b in zip(edges[0], edges[1], strict=True)}) == 1
    assert edges[2][250] - edges[1][250] < edges[2][50] - edges[1][50]
    assert max(edges[2]) < 105.001


def test_render_titles_each_ring() -> None:
    svg = render("octocat", RINGS)
    assert svg.count("contributions</title>") == 3
    assert "2025 · 1,095 contributions" in svg


def test_story_reads_the_last_ring() -> None:
    days = (0,) * 200 + (2,) * 30 + (0,) * 10 + (1,) * 100
    profile = Profile("octocat", "Mona", "", {}, [], 0)
    data = summarize(profile, [Ring(2025, (0,) * 365), Ring(2026, days)])
    assert data["streak"] == {"days": 100, "start": "2026-08-29", "end": "2026-12-06"}
    assert data["months"] == [0] * 6 + [24, 39, 30, 31, 30, 6]
    assert (data["tree"], data["persona"], data["previous"]) == ("Sprout", "late", 0)


def test_forest_rows_every_tree() -> None:
    svg = forest([("octocat", RINGS), ("hubot", RINGS[:2])] + [("mona", RINGS)] * 3, "dark")
    assert "@octocat" in svg and "@hubot" in svg and 'width="1760" height="1200"' in svg
    assert svg.count("contributions</title>") == 14


def test_checkup_names_what_keeps_work_out(monkeypatch: pytest.MonkeyPatch) -> None:
    headers = {"/user": {"X-OAuth-Scopes": "repo, user"}, "/user/repos?per_page=1": {}}
    emails = [
        {"email": "Me@Work.dev", "verified": True},
        {"email": "me@home.dev", "verified": False},
    ]
    monkeypatch.setattr(github, "_get", lambda _, path: (emails, headers.get(path, {})))
    assert [ok for ok, _ in github.checkup("token", "me@work.dev")] == [True, True, True]
    headers["/user"] = {"X-OAuth-Scopes": "repo"}
    headers["/user/repos?per_page=1"] = {"X-GitHub-SSO": "partial-results; organizations=7,9"}
    findings = github.checkup("token", "me@home.dev")
    assert [ok for ok, _ in findings] == [False, False, False]
    assert "read:user" in findings[0][1] and "2 organisation" in findings[1][1]


def test_gitlab_events_join_their_days(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = (
        type("Page", (io.BytesIO,), {"headers": {"X-Next-Page": after}})(body)
        for body, after in [
            (b'[{"created_at": "2025-01-02T10:00:00Z"}]', "2"),
            (
                b'[{"created_at": "2025-01-02T23:00:00Z"}, {"created_at": "2023-05-01T09:00:00Z"}]',
                "",
            ),
        ]
    )
    monkeypatch.setattr("urllib.request.urlopen", lambda _: next(pages))
    rings = gitlab.add(RINGS[1:], "mona", "", "https://gitlab.example")
    assert rings[0].days[:3] == (3, 5, 3) and [r.total for r in rings] == [1097, 500]


def test_web_serves_stories_and_explains_misses(monkeypatch: pytest.MonkeyPatch) -> None:
    def fetch(login: str, token: str, today: date) -> tuple[Profile, list[Ring]]:
        if login == "octocat":
            return Profile("octocat", "Mona", "", {}, [], 0), RINGS
        raise {"ghost": RuntimeError([{"type": "NOT_FOUND"}])}.get(login, URLError("down"))

    monkeypatch.setattr(web, "fetch", fetch)
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    pages = {
        "/": "your-login",
        "/octocat": '"login":"octocat"',
        "/ghost": "no GitHub user called ghost",
        "/a.php": "no GitHub user called a.php",
        "/hubot": "GitHub is busy",
    }
    sent: list[str] = []
    for path, text in pages.items():
        body = web.app({"PATH_INFO": path}, lambda status, _: sent.append(status))
        assert text in body[0].decode()
    assert sent == ["200 OK", "200 OK", "404 Not Found", "404 Not Found", "503 Service Unavailable"]
