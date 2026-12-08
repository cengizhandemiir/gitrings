# gitrings

Your GitHub years as tree rings: counted honestly, private work included, nothing leaked.

Try it in the browser at [gitrings.vercel.app](https://gitrings.vercel.app): type a login and get that year as a story. The site shows what the public profile shows; Sign in with GitHub adds your own private work by repository and language, read once with your token, which is then revoked and never stored. Add `?year=2025` for an earlier year (in January the site shows the year that just ended) or `?vs=<login>` to draw two histories on one scale. The site counts page views (page, referrer, country, browser) without cookies or IP addresses; its live globe shows the city where each story was opened, never who opened it or whose story it was. The CLI and the Action below read with your own token.

## How to read the rings

| In a tree | In gitrings |
|---|---|
| The pith at the centre | The year you joined GitHub |
| One growth ring per year | One ring per calendar year |
| A wide ring is a good growing season | Ring width grows with that year's contributions, square-root scaled so one huge year does not flatten the rest |
| An uneven ring edge | Busy weeks push the ring outward, quiet weeks keep it thin. The edge is your year's daily rhythm, clockwise from January at 12 o'clock |
| Earlywood and latewood bands | Fine grain lines fill each ring, more of them in a wider year |
| Bark | The outermost ring, in the accent colour, is the current year, still growing: the days ahead stay thin until they happen |

## Why

Hosted "wrapped" sites add up the whole contribution calendar and call it commits, miss private work, and keep serving stale cached zeros. gitrings runs with your own token, on your machine or your own Actions runner. The image only ever contains daily counts and yearly totals, never repository, organisation or branch names.

## Usage

```bash
pip install gitrings
gitrings <login> --theme dark --out rings.svg --story year.html
```

The card draws itself ring by ring when the README loads, and holds still for readers who ask for reduced motion.

`--vs <login>` also writes `rings-vs-<login>.svg`: your tree next to someone else's, both on one scale, so the busier history draws the wider trunk. The other tree shows only what GitHub makes public for that account.

`--forest <login> [<login> ...]` also writes `rings-forest.svg`: your tree and theirs on that same shared scale, four to a row, for a team page or a team README. Put `--forest` after your own login. Each account costs one GitHub request for every three years it has existed, so a team of five long-time users takes under a minute.

`--gitlab <user>` adds that GitLab account's events to the same rings, day by day, counted the way GitLab's own calendar counts them. GitLab deletes events older than three years, so older rings stay GitHub-only. `GITLAB_URL` points at a self-managed instance (default `https://gitlab.com`), and `GITLAB_TOKEN`, a token with `read_user`, counts private projects too; without it GitLab shows only public events, and GitLab.com blocks anonymous requests from an IP address for an hour after a few dozen.

`--story` also writes `year.html`, a tap-through story of the current year: your ring, its size class, the month and weekday it grew most, its shape, your longest run, what it is made of and which languages fed it, ending in a card studio: four layouts (Trunk, Bento, Headline and a 1600×900 Wide one) in five colourways, saved, copied or shared as a PNG, plus the workflow and the snippet that keep the animated card in your profile README. The soundtrack starts off; the sound button cycles through three moods (Forest, Lofi, Pulse), all generated in the browser with the Web Audio API, and in each the melody follows your weekly contribution counts, so there is nothing to download or license. The page holds the same daily counts and totals as the card, plus language names and your avatar URL; it loads fonts from Fontshare and Bunny Fonts and icons from unpkg.

The token comes from `GITHUB_TOKEN`, or from `gh auth token` when that is unset. For private contributions to be counted in detail, a classic token needs the `repo` and `user` scopes; without the user scope GitHub reports private work only as an anonymous total.

`gitrings --doctor` checks what keeps work out of the rings: whether the token has `repo` and `read:user`, whether an organisation's SAML SSO is still waiting for the token to be authorised, and whether `git config user.email` is a verified email on your account (GitHub only counts commits from those; the check needs `user:email`). It prints `ok` or `fix` per line and exits 1 if anything needs fixing.

### Daily card in your profile README

Save this as `.github/workflows/gitrings.yml` in your profile repository (`<login>/<login>`):

```yaml
name: gitrings
on:
  schedule:
    - cron: '17 4 * * *'
  workflow_dispatch:
permissions:
  contents: write
jobs:
  rings:
    runs-on: ubuntu-latest
    steps:
      - uses: cengizhandemiir/gitrings@main
        with:
          token: ${{ secrets.GITRINGS_TOKEN }}
```

Every day it draws `gitrings.svg` and `gitrings-dark.svg` and force-pushes them as the only commit on a `gitrings` branch, so the repository does not grow. Without a `GITRINGS_TOKEN` secret it reads with the workflow's own token, which counts what your public profile shows: private work too, as daily counts, when "Private contributions" is on in your profile settings. With that setting off, a classic token with `repo` and `read:user` as the secret still counts it. Inputs: `login` (default: the repository owner), `token`, `branch` (default: `gitrings`). Then put the card in your README, dark or light to match the reader:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/<login>/<login>/gitrings/gitrings-dark.svg">
  <img alt="@<login>'s GitHub years as tree rings" src="https://raw.githubusercontent.com/<login>/<login>/gitrings/gitrings.svg">
</picture>
```

## License

MIT
