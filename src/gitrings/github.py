import json
import urllib.request
from datetime import date
from itertools import batched
from typing import Any

from gitrings.rings import Profile, Ring

API = "https://api.github.com/graphql"
PROFILE = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt name avatarUrl
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions totalPullRequestContributions
      totalPullRequestReviewContributions totalIssueContributions
      totalRepositoryContributions restrictedContributionsCount
      commitContributionsByRepository(maxRepositories: 100) {
        contributions { totalCount }
        repository { isPrivate primaryLanguage { name color } }
      }
    }
  }
}
"""
CALENDAR = """
y{end.year}: contributionsCollection(from: "{end.year}-01-01T00:00:00Z", to: "{end}T23:59:59Z") {{
  contributionCalendar {{ weeks {{ contributionDays {{ date contributionCount }} }} }}
}}
"""
KINDS = {
    "commits": "totalCommitContributions",
    "pullRequests": "totalPullRequestContributions",
    "reviews": "totalPullRequestReviewContributions",
    "issues": "totalIssueContributions",
    "repositories": "totalRepositoryContributions",
    "restricted": "restrictedContributionsCount",
}


def _query(token: str, query: str, variables: dict[str, str]) -> Any:
    request = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "gitrings"},
    )
    with urllib.request.urlopen(request) as response:
        body = json.load(response)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def _window(login: str, year: int, end: date) -> dict[str, str]:
    return {"login": login, "from": f"{year}-01-01T00:00:00Z", "to": f"{end}T23:59:59Z"}


def fetch(login: str, token: str, today: date) -> tuple[Profile, list[Ring]]:
    user = _query(token, PROFILE, _window(login, today.year, today))["user"]
    collection = user["contributionsCollection"]
    languages: dict[str, tuple[str, int]] = {}
    private = 0
    for entry in collection["commitContributionsByRepository"]:
        count = entry["contributions"]["totalCount"]
        private += count if entry["repository"]["isPrivate"] else 0
        language = entry["repository"]["primaryLanguage"]
        if language:
            color, total = languages.get(language["name"], (language["color"] or "#888888", 0))
            languages[language["name"]] = (color, total + count)
    profile = Profile(
        login=login,
        name=user["name"] or login,
        avatar=user["avatarUrl"],
        kinds={kind: collection[field] for kind, field in KINDS.items()},
        languages=sorted(
            ((name, color, total) for name, (color, total) in languages.items()),
            key=lambda language: -language[2],
        ),
        private_commits=private,
    )
    ends = [
        min(today, date(year, 12, 31)) for year in range(int(user["createdAt"][:4]), today.year + 1)
    ]
    calendars: dict[str, Any] = {}
    for chunk in batched(ends, 3):
        fields = "".join(CALENDAR.format(end=end) for end in chunk)
        query = f"query($login: String!) {{ user(login: $login) {{ {fields} }} }}"
        calendars |= _query(token, query, {"login": login})["user"]
    rings = []
    for end in ends:
        weeks = calendars[f"y{end.year}"]["contributionCalendar"]["weeks"]
        days = tuple(
            day["contributionCount"]
            for week in weeks
            for day in week["contributionDays"]
            if day["date"].startswith(str(end.year)) and day["date"] <= end.isoformat()
        )
        rings.append(Ring(end.year, days))
    return profile, rings
