import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from email.message import Message
from itertools import batched
from typing import Any

from gitrings.rings import Profile, Ring

API = "https://api.github.com/graphql"
REST = "https://api.github.com"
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
    fields = ("".join(CALENDAR.format(end=end) for end in chunk) for chunk in batched(ends, 3))
    queries = (f"query($login: String!) {{ user(login: $login) {{ {f} }} }}" for f in fields)
    with ThreadPoolExecutor() as pool:
        for part in pool.map(lambda query: _query(token, query, {"login": login}), queries):
            calendars |= part["user"]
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


def _get(token: str, path: str) -> tuple[Any, Message]:
    request = urllib.request.Request(
        REST + path, headers={"Authorization": f"bearer {token}", "User-Agent": "gitrings"}
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response), response.headers


def checkup(token: str, git_email: str) -> list[tuple[bool, str]]:
    """What keeps work out of the rings: token scopes, SSO authorisation, the git commit email."""
    listed = _get(token, "/user")[1].get("X-OAuth-Scopes")
    scopes = {scope.strip() for scope in (listed or "").split(",")}
    scopes |= {"read:user"} if "user" in scopes else set()
    missing = " and ".join(sorted({"repo", "read:user"} - scopes))
    if listed is None:
        findings = [(False, "fine-grained and app tokens hide their scopes: use a classic token")]
    elif missing:
        findings = [(False, f"token lacks {missing}: private work counts only as a total")]
    else:
        findings = [(True, "token has repo and read:user")]
    sso = _get(token, "/user/repos?per_page=1")[1].get("X-GitHub-SSO", "")
    if orgs := sso.partition("organizations=")[2]:
        blocked = f"{len(orgs.split(','))} organisation(s)"
        findings.append(
            (False, f"SSO keeps out {blocked}: authorise at https://github.com/settings/tokens")
        )
    else:
        findings.append((True, "no organisation is waiting for SSO authorisation"))
    try:
        emails = _get(token, "/user/emails")[0]
    except urllib.error.HTTPError:
        findings.append((False, "the token needs user:email to check your git email"))
        return findings
    if git_email.lower() in {entry["email"].lower() for entry in emails if entry["verified"]}:
        findings.append((True, f"git commits as {git_email}, a verified email of yours"))
    else:
        unknown = git_email or "(no user.email)"
        findings.append(
            (False, f"commits as {unknown} go uncounted: https://github.com/settings/emails")
        )
    return findings
