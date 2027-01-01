"""Analytical physics, cubic-bezier easing, and arc-length spline math.

Powered by FluidFrame Motion Studio math by Shihab Miah (https://github.com/Shihab-Miah).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

Point2D = tuple[float, float]


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if value < lo else (hi if value > hi else value)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def cubic_bezier(p1x: float, p1y: float, p2x: float, p2y: float) -> Callable[[float], float]:
    cx = 3.0 * p1x
    bx = 3.0 * (p2x - p1x) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * p1y
    by = 3.0 * (p2y - p1y) - cy
    ay = 1.0 - cy - by

    def sx(u: float) -> float:
        return ((ax * u + bx) * u + cx) * u

    def sy(u: float) -> float:
        return ((ay * u + by) * u + cy) * u

    def dx(u: float) -> float:
        return (3.0 * ax * u + 2.0 * bx) * u + cx

    def solve(t: float) -> float:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        u = t
        for _ in range(8):
            err = sx(u) - t
            if abs(err) < 1e-7:
                return sy(u)
            d = dx(u)
            if abs(d) < 1e-6:
                break
            u -= err / d
        lo, hi = 0.0, 1.0
        u = clamp(u, lo, hi)
        for _ in range(16):
            v = sx(u)
            if abs(v - t) < 1e-7:
                break
            if v < t:
                lo = u
            else:
                hi = u
            u = 0.5 * (lo + hi)
        return sy(u)

    return solve


EASING_PRESETS: dict[str, tuple[float, float, float, float]] = {
    "arrival": (0.14, 1.0, 0.28, 1.0),
    "departure": (0.68, 0.0, 0.86, 0.0),
    "glide": (0.62, 0.0, 0.34, 1.0),
    "snap-settle": (0.22, 1.32, 0.44, 1.0),
    "heavy-land": (0.18, 0.92, 0.26, 1.0),
    "gentle-drift": (0.42, 0.0, 0.58, 1.0),
}


def get_easing(name: str) -> Callable[[float], float]:
    key = name.strip().lower()
    if key not in EASING_PRESETS:
        raise ValueError(f"Unknown easing '{name}'. Choices: {', '.join(sorted(EASING_PRESETS))}")
    return cubic_bezier(*EASING_PRESETS[key])


@dataclass(frozen=True)
class SpringConfig:
    stiffness: float = 190.0
    damping: float = 24.0
    mass: float = 1.0

    @property
    def omega0(self) -> float:
        return math.sqrt(self.stiffness / self.mass)

    @property
    def zeta(self) -> float:
        return self.damping / (2.0 * math.sqrt(self.stiffness * self.mass))


SPRING_PRESETS: dict[str, SpringConfig] = {
    "silky": SpringConfig(155.0, 25.0, 1.0),
    "taut": SpringConfig(310.0, 28.0, 1.0),
    "buoyant": SpringConfig(220.0, 16.0, 1.0),
    "weighted": SpringConfig(135.0, 22.0, 1.6),
    "micro": SpringConfig(420.0, 34.0, 0.9),
}


def analytical_spring(
    t: float,
    start: float = 0.0,
    target: float = 1.0,
    v0: float = 0.0,
    preset: str = "silky",
) -> float:
    if t <= 0.0:
        return start
    cfg = SPRING_PRESETS[preset]
    x0 = start - target
    w0 = cfg.omega0
    zeta = cfg.zeta
    if zeta < 1.0 - 1e-6:
        wd = w0 * math.sqrt(1.0 - zeta * zeta)
        env = math.exp(-zeta * w0 * t)
        b = (v0 + zeta * w0 * x0) / wd
        disp = env * (x0 * math.cos(wd * t) + b * math.sin(wd * t))
    elif zeta > 1.0 + 1e-6:
        root = math.sqrt(zeta * zeta - 1.0)
        r1 = -w0 * (zeta - root)
        r2 = -w0 * (zeta + root)
        c1 = (v0 - r2 * x0) / (r1 - r2)
        c2 = x0 - c1
        disp = c1 * math.exp(r1 * t) + c2 * math.exp(r2 * t)
    else:
        env = math.exp(-w0 * t)
        disp = env * (x0 + (v0 + w0 * x0) * t)
    return target + disp


class ArcLengthSpline:
    """Arc-length parameterized centripetal Catmull-Rom spline."""

    def __init__(self, control_points: Sequence[Point2D], samples_per_seg: int = 18) -> None:
        pts = list(control_points)
        if len(pts) < 2:
            raise ValueError("Need at least 2 control points")
        first_pad = (2.0 * pts[0][0] - pts[1][0], 2.0 * pts[0][1] - pts[1][1])
        last_pad = (2.0 * pts[-1][0] - pts[-2][0], 2.0 * pts[-1][1] - pts[-2][1])
        padded = [first_pad] + pts + [last_pad]
        self.samples: list[tuple[float, float, float]] = []
        dist = 0.0
        prev: Point2D | None = None
        for i in range(len(pts) - 1):
            p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
            start_j = 0 if i == 0 else 1
            for j in range(start_j, samples_per_seg + 1):
                pt = _catmull(p0, p1, p2, p3, j / samples_per_seg)
                if prev is not None:
                    dist += math.hypot(pt[0] - prev[0], pt[1] - prev[1])
                self.samples.append((dist, pt[0], pt[1]))
                prev = pt
        self.total_length = dist

    def sample(self, progress: float) -> Point2D:
        s = clamp(progress) * self.total_length
        if s <= 0.0:
            return (self.samples[0][1], self.samples[0][2])
        if s >= self.total_length:
            return (self.samples[-1][1], self.samples[-1][2])
        lo, hi = 0, len(self.samples) - 1
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if self.samples[mid][0] <= s:
                lo = mid
            else:
                hi = mid
        s0, x0, y0 = self.samples[lo]
        s1, x1, y1 = self.samples[hi]
        f = (s - s0) / max(1e-6, s1 - s0)
        return (lerp(x0, x1, f), lerp(y0, y1, f))


def _catmull(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, u: float, alpha: float = 0.5) -> Point2D:
    def tj(ti: float, a: Point2D, b: Point2D) -> float:
        return ti + max(1e-5, math.hypot(b[0] - a[0], b[1] - a[1]) ** alpha)

    t0 = 0.0
    t1 = tj(t0, p0, p1)
    t2 = tj(t1, p1, p2)
    t3 = tj(t2, p2, p3)
    tt = lerp(t1, t2, clamp(u))

    def blend(a: Point2D, b: Point2D, ta: float, tb: float) -> Point2D:
        w = (tt - ta) / max(1e-6, tb - ta)
        return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)

    a1 = blend(p0, p1, t0, t1)
    a2 = blend(p1, p2, t1, t2)
    a3 = blend(p2, p3, t2, t3)
    return blend(blend(a1, a2, t0, t2), blend(a2, a3, t1, t3), t1, t2)
