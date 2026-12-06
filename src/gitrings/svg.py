from math import ceil, cos, pi, sin, sqrt

from gitrings.rings import Ring, boundaries

WIDTH = 480
HEIGHT = 600
CX = 240
CY = 300
PITH = 6.0
SPAN = 168.0
MIN_WIDTH = 5.0
SAMPLES = 360
FONT = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

THEMES = {
    "light": {"bg": "#E8ECE1", "line": "#0F1712", "accent": "#F2552C"},
    "dark": {"bg": "#0C1410", "line": "#E8ECE1", "accent": "#FFB23E"},
}

STYLE = """<style>
.edge { stroke-dasharray: 1; stroke-dashoffset: 1; }
.edge { animation: draw 1.6s cubic-bezier(.22,1,.36,1) forwards; }
.grain { opacity: 0; animation: fade 1.2s ease-out forwards; }
@keyframes draw { to { stroke-dashoffset: 0; } }
@keyframes fade { to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) {
  .edge, .grain { animation: none; stroke-dashoffset: 0; opacity: 1; }
}
</style>"""


def _path(radii: list[float], cx: float, cy: float) -> str:
    step = 2 * pi / len(radii)
    points = (
        f"{cx + r * sin(j * step):.1f},{cy - r * cos(j * step):.1f}" for j, r in enumerate(radii)
    )
    return "M" + " L".join(points) + " Z"


def _trunk(
    rings: list[Ring], span: float, cx: float, cy: float, colors: dict[str, str]
) -> list[str]:
    edges = boundaries(rings, PITH, span, MIN_WIDTH, SAMPLES)
    parts = [
        f'<path d="{_path(edges[-1], cx, cy)}" fill="{colors["line"]}" opacity="0.05"/>',
        f'<g fill="none" stroke="{colors["line"]}" stroke-linejoin="round">',
    ]
    previous = [PITH] * SAMPLES
    for index, (ring, edge) in enumerate(zip(rings, edges, strict=True)):
        delay = index * 0.22
        width = sum(e - p for e, p in zip(edge, previous, strict=True)) / SAMPLES
        count = min(10, int(width / 5))
        for n in range(1, count + 1):
            grain = [p + (e - p) * n / (count + 1) for p, e in zip(previous, edge, strict=True)]
            parts.append(
                f'<path class="grain" d="{_path(grain, cx, cy)}" stroke-width="0.6" '
                f'stroke-opacity="0.32" style="animation-delay:{delay + 0.5:.2f}s"/>'
            )
        latest = index == len(rings) - 1
        stroke = (
            f' stroke="{colors["accent"]}" stroke-width="2.4"' if latest else ' stroke-width="1.4"'
        )
        parts.append(
            f'<path class="edge" d="{_path(edge, cx, cy)}" pathLength="1"{stroke} '
            f'style="animation-delay:{delay:.2f}s">'
            f"<title>{ring.year} · {ring.total:,} contributions</title></path>"
        )
        previous = edge
    parts += ["</g>", f'<circle cx="{cx}" cy="{cy}" r="{PITH - 1}"/>']
    return parts


def _stat(x: int, label: str, value: str, top: int = 0) -> str:
    return (
        f'<text x="{x}" y="{top + 530}" font-size="12" opacity="0.6">{label}</text>'
        f'<text x="{x}" y="{top + 558}" font-size="20" font-weight="700">{value}</text>'
    )


def render(login: str, rings: list[Ring], theme: str = "light") -> str:
    colors = THEMES[theme]
    total = sum(ring.total for ring in rings)
    widest = max(rings, key=lambda ring: ring.total)
    summary = ", ".join(f"{ring.year}: {ring.total:,} contributions" for ring in rings)
    noun = "ring" if len(rings) == 1 else "rings"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" font-family="{FONT}" fill="{colors["line"]}">',
        f"<title>@{login}'s GitHub years as tree rings</title>",
        f"<desc>{summary}</desc>",
        STYLE,
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="24" fill="{colors["bg"]}"/>',
        f'<g font-family="{MONO}" font-size="12" opacity="0.6">'
        f'<text x="32" y="44">@{login}</text>'
        f'<text x="{WIDTH - 32}" y="44" text-anchor="end">gitrings</text></g>',
        f'<text x="30" y="88" font-size="30" font-weight="700" letter-spacing="-0.6">'
        f"{len(rings)} {noun} since {rings[0].year}</text>",
        *_trunk(rings, SPAN, CX, CY, colors),
        f'<line x1="32" y1="500" x2="{WIDTH - 32}" y2="500" stroke="{colors["line"]}" '
        'stroke-opacity="0.18"/>',
        _stat(32, "Contributions", f"{total:,}"),
        _stat(184, "Widest ring", f"{widest.year} · {widest.total:,}"),
        _stat(352, "First ring", f"{rings[0].year}"),
        "</svg>",
    ]
    return "\n".join(parts)


def forest(trees: list[tuple[str, list[Ring]]], theme: str = "light") -> str:
    """Trees on one scale, four to a row: the busier history draws the wider trunk."""
    colors = THEMES[theme]
    cell, cols = WIDTH - 40, min(len(trees), 4)
    width, height = cell * cols, HEIGHT * ceil(len(trees) / cols)
    weights = [sum(sqrt(ring.total) for ring in rings) for _, rings in trees]
    spare = SPAN - MIN_WIDTH * max(len(rings) for _, rings in trees)
    names = ", ".join(f"@{login}" for login, _ in trees)
    vs = f'<text x="{width / 2}" y="84">vs</text>' if len(trees) == 2 else ""
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" font-family="{FONT}" fill="{colors["line"]}">',
        f"<title>{names}: GitHub years as tree rings</title>",
        STYLE,
        f'<rect width="{width}" height="{height}" rx="24" fill="{colors["bg"]}"/>',
        f'<g font-family="{MONO}" font-size="12" opacity="0.6" text-anchor="middle">'
        f'<text x="{width / 2}" y="44">gitrings</text>{vs}</g>',
    ]
    for index, ((login, rings), weight) in enumerate(zip(trees, weights, strict=True)):
        x, y = cell * (index % cols), HEIGHT * (index // cols)
        span = MIN_WIDTH * len(rings) + spare * weight / (max(weights) or 1.0)
        widest = max(rings, key=lambda ring: ring.total)
        parts += [
            f'<text x="{x + 32}" y="{y + 88}" font-size="26" font-weight="700" '
            f'letter-spacing="-0.5">@{login}</text>',
            *_trunk(rings, span, x + cell / 2, y + CY, colors),
            f'<line x1="{x + 32}" y1="{y + 500}" x2="{x + cell - 32}" y2="{y + 500}" '
            f'stroke="{colors["line"]}" stroke-opacity="0.18"/>',
            _stat(x + 32, "Contributions", f"{sum(ring.total for ring in rings):,}", y),
            _stat(x + 184, "Widest ring", f"{widest.year} · {widest.total:,}", y),
        ]
        if index % cols:
            parts.append(
                f'<line x1="{x}" y1="{y + 120}" x2="{x}" y2="{y + 480}" '
                f'stroke="{colors["line"]}" stroke-opacity="0.12"/>'
            )
    parts.append("</svg>")
    return "\n".join(parts)
