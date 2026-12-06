from calendar import isleap
from dataclasses import dataclass
from math import sqrt

SWAY = 0.4


@dataclass(frozen=True)
class Ring:
    year: int
    days: tuple[int, ...]

    @property
    def total(self) -> int:
        return sum(self.days)

    @property
    def length(self) -> int:
        return 366 if isleap(self.year) else 365


@dataclass(frozen=True)
class Profile:
    login: str
    name: str
    avatar: str
    kinds: dict[str, int]
    languages: list[tuple[str, str, int]]
    private_commits: int


def widths(rings: list[Ring], span: float, min_width: float) -> list[float]:
    weights = [sqrt(ring.total) for ring in rings]
    spare = span - min_width * len(rings)
    scale = spare / sum(weights) if sum(weights) else 0.0
    return [min_width + weight * scale for weight in weights]


def _smooth(values: list[float], window: int) -> list[float]:
    half = window // 2
    size = len(values)
    return [
        sum(values[(i + k) % size] for k in range(-half, half + 1)) / (2 * half + 1)
        for i in range(size)
    ]


def growth(ring: Ring, samples: int) -> list[float]:
    """Thickness factor per angle, mean 1: busy weeks bulge, quiet weeks and days ahead thin."""
    days = [j * ring.length // samples for j in range(samples)]
    counts = [float(ring.days[day]) if day < len(ring.days) else 0.0 for day in days]
    activity = _smooth(_smooth(counts, 21), 21)
    top = max(activity) or 1.0
    mean = sum(activity) / samples / top
    return [1 + SWAY * (value / top - mean) for value in activity]


def boundaries(
    rings: list[Ring], pith: float, span: float, min_width: float, samples: int
) -> list[list[float]]:
    radius = [pith] * samples
    outer = []
    for ring, width in zip(rings, widths(rings, span, min_width), strict=True):
        radius = [r + width * g for r, g in zip(radius, growth(ring, samples), strict=True)]
        outer.append(radius)
    scale = min(1.0, (pith + span) / max(outer[-1]))
    return [[r * scale for r in edge] for edge in outer]
