import os
import re
from collections.abc import Callable
from datetime import date
from html import escape
from importlib.resources import files
from typing import Any
from urllib.error import URLError

from gitrings import story
from gitrings.github import fetch

LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}")


def app(environ: dict[str, Any], start_response: Callable[..., object]) -> list[bytes]:
    """Serves the landing page at / and anyone's year story at /<login>, cached by the CDN."""
    login = environ["PATH_INFO"].strip("/")
    missing = f"There is no GitHub user called {escape(login)}."
    status, note, page = "200 OK", "", ""
    if login and not LOGIN.fullmatch(login):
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
    if status == "200 OK":
        headers.append(("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400"))
    start_response(status, headers)
    landing = files("gitrings").joinpath("landing.html").read_text()
    return [(page or landing.replace("__NOTE__", note)).encode()]
