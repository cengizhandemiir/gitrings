import json
from datetime import date, timedelta
from importlib.resources import files

from gitrings.rings import Profile, Ring, boundaries

TREES = [
    (9000, "Sequoia"),
    (4000, "Redwood"),
    (2000, "Cedar"),
    (1000, "Oak"),
    (500, "Birch"),
    (200, "Sapling"),
    (50, "Sprout"),
    (0, "Seed"),
]


def summarize(profile: Profile, rings: list[Ring]) -> dict[str, object]:
    ring = rings[-1]
    start = date(ring.year, 1, 1)
    months, weekdays = [0] * 12, [0] * 7
    run, streak = 0, (0, 0)
    for offset, count in enumerate(ring.days):
        day = start + timedelta(offset)
        months[day.month - 1] += count
        weekdays[day.weekday()] += count
        run = run + 1 if count else 0
        streak = max(streak, (run, -offset))
    end = start + timedelta(-streak[1])
    weeks = [sum(ring.days[i : i + 7]) for i in range(0, len(ring.days), 7)]
    late = sum(ring.days[(date(ring.year, 7, 1) - start).days :]) / max(1, ring.total)
    active_weeks = sum(1 for week in weeks if week)
    persona = (
        "dormant"
        if not ring.total
        else "evergreen"
        if active_weeks >= 0.75 * len(weeks)
        else "late"
        if late >= 0.65
        else "early"
        if late <= 0.35
        else "steady"
    )
    best = max(range(len(ring.days)), key=ring.days.__getitem__)
    edges = boundaries(rings, pith=0.05, span=0.95, min_width=0.035, samples=180)
    return {
        "login": profile.login,
        "name": profile.name,
        "avatar": profile.avatar,
        "year": ring.year,
        "joined": rings[0].year,
        "total": ring.total,
        "previous": rings[-2].total if len(rings) > 1 else None,
        "rings": [
            {"year": r.year, "total": r.total, "edge": [round(x, 4) for x in edge]}
            for r, edge in zip(rings, edges, strict=True)
        ],
        "days": ring.days,
        "months": months,
        "weekdays": weekdays,
        "streak": {
            "days": streak[0],
            "start": (end - timedelta(streak[0] - 1)).isoformat(),
            "end": end.isoformat(),
        },
        "best": {"date": (start + timedelta(best)).isoformat(), "count": ring.days[best]},
        "activeDays": sum(1 for count in ring.days if count),
        "activeWeeks": active_weeks,
        "weeks": len(weeks),
        "late": round(late, 3),
        "persona": persona,
        "tree": next(name for floor, name in TREES if ring.total >= floor),
        "kinds": profile.kinds,
        "privateCommits": profile.private_commits,
        "languages": [
            {"name": name, "color": color, "commits": commits}
            for name, color, commits in profile.languages
        ],
    }


def render(profile: Profile, rings: list[Ring]) -> str:
    data = json.dumps(summarize(profile, rings), separators=(",", ":")).replace("</", "<\\/")
    return files("gitrings").joinpath("story.html").read_text().replace("__GITRINGS__", data)
