import json
import urllib.request
from collections import Counter
from datetime import date, timedelta

from gitrings.rings import Ring


def add(rings: list[Ring], user: str, token: str, base: str) -> list[Ring]:
    """Adds a GitLab user's events per day, counted as GitLab's calendar does; it keeps 3 years."""
    counts: Counter[str] = Counter()
    page = "1"
    while page:
        request = urllib.request.Request(
            f"{base}/api/v4/users/{user}/events?per_page=100&page={page}",
            headers={"User-Agent": "gitrings"} | ({"PRIVATE-TOKEN": token} if token else {}),
        )
        with urllib.request.urlopen(request) as response:
            counts.update(event["created_at"][:10] for event in json.load(response))
            page = response.headers.get("X-Next-Page", "")
    return [
        Ring(
            ring.year,
            tuple(
                count + counts[(date(ring.year, 1, 1) + timedelta(day)).isoformat()]
                for day, count in enumerate(ring.days)
            ),
        )
        for ring in rings
    ]
