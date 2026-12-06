import pytest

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
