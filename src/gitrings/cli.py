import argparse
import os
import subprocess
from datetime import date
from pathlib import Path

from gitrings import story, svg
from gitrings.github import fetch


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="gitrings", description="Draw your GitHub years as tree rings."
    )
    parser.add_argument("login")
    parser.add_argument("--theme", choices=sorted(svg.THEMES), default="light")
    parser.add_argument("--out", type=Path, default=Path("gitrings.svg"))
    parser.add_argument("--story", type=Path, help="also write the animated year story")
    parser.add_argument("--vs", metavar="LOGIN", help="also draw your rings next to LOGIN's")
    parser.add_argument("--forest", nargs="+", metavar="LOGIN", help="also draw your team's forest")
    args = parser.parse_args()
    token = (
        os.environ.get("GITHUB_TOKEN")
        or subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, check=True
        ).stdout.strip()
    )
    profile, rings = fetch(args.login, token, date.today())
    args.out.write_text(svg.render(args.login, rings, args.theme))
    print(f"{args.out}: {len(rings)} rings")
    if args.story:
        args.story.write_text(story.render(profile, rings))
        print(f"{args.story}: {rings[-1].year} story")
    if args.vs:
        _, other = fetch(args.vs, token, date.today())
        pair = args.out.with_stem(f"{args.out.stem}-vs-{args.vs}")
        pair.write_text(svg.forest([(args.login, rings), (args.vs, other)], args.theme))
        print(f"{pair}: {args.login} vs {args.vs}")
    if args.forest:
        trees = [(args.login, rings)]
        trees += [(login, fetch(login, token, date.today())[1]) for login in args.forest]
        grove = args.out.with_stem(f"{args.out.stem}-forest")
        grove.write_text(svg.forest(trees, args.theme))
        print(f"{grove}: {len(trees)} trees")
