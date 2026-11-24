"""Anchor corners and cards to the bookmakers' own lines.

The Machine's corner model alone has no skill over a league average; the
bookmakers' corner and card lines do. So, like goals, the expected corners
and cards for a fixture are fitted to the de-margined over/under prices
across every line on offer. The Machine's own model only splits the total
between the two teams.
"""
from __future__ import annotations

import copy
import math
import re

import numpy as np

from .simulate import DEFAULT_STATS, MatchExpectation, _nb

# catalog prefix in parsed quotes -> stat in MatchExpectation.stats
PREFIX = {"corners": "corners-over-under", "cards": "bookings-over-under"}
SCALES = np.exp(np.linspace(-0.6, 0.6, 61))


def _lines(quotes: dict, prefix: str) -> list[tuple[float, float, int]]:
    """[(line, fair P(over), books)] for .5 lines quoted on both sides."""
    out = []
    for k, q in quotes.items():
        m = re.fullmatch(rf"{prefix}-over-(\d+)-5", k)
        if not m:
            continue
        under = quotes.get(f"{prefix}-under-{m.group(1)}-5")
        if not under:
            continue
        po, pu = 1 / q["median"], 1 / under["median"]
        p = po / (po + pu)
        # central lines only: longshot prices carry extra margin (favourite-
        # longshot bias), which de-margining leaves in the tails
        if 0.2 <= p <= 0.8:
            out.append((int(m.group(1)) + 0.5, p, min(q["books"], under["books"])))
    return sorted(out)


def _totals(stats: dict, key: str, scale: float, n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if key == "corners":
        mh, ma, k, s1 = stats["corners"]
        return sum(_nb(rng, m * f, k, n) for m in (mh * scale, ma * scale) for f in (s1, 1 - s1))
    yh, ya, ky, sy = stats["yellows"]
    rh, ra, _, _ = stats["reds"]
    y = sum(_nb(rng, m * f, ky, n) for m in (yh * scale, ya * scale) for f in (sy, 1 - sy))
    r = (rng.random(n) < min(rh * scale, 0.9)).astype(int) + (rng.random(n) < min(ra * scale, 0.9)).astype(int)
    return y + r


def anchor_stats(exp: MatchExpectation, quotes: dict, n: int = 20000, seed: int = 7) -> tuple[MatchExpectation, dict]:
    """Return a copy of exp with corners/cards rescaled to the bookmaker lines,
    plus a short report of what was anchored."""
    out = copy.deepcopy(exp)
    stats = {**DEFAULT_STATS, **(exp.stats or {})}
    report = {}
    for key, prefix in PREFIX.items():
        lines = _lines(quotes or {}, prefix)
        if not lines or sum(b for *_, b in lines) < 3:
            continue
        best = None
        for f in SCALES:
            t = _totals(stats, key, f, n, seed)
            err = 0.0
            for line, p, books in lines:
                pm = min(max((t > line).mean(), 1e-4), 1 - 1e-4)
                err += books * (math.log(pm / (1 - pm)) - math.log(p / (1 - p))) ** 2
            if best is None or err < best[0]:
                best = (err, f, float(t.mean()))
        err, f, mean = best
        books = sum(b for *_, b in lines)
        if err / books > 0.15:  # lines disagree with any single NB shape: don't trust it
            report[key] = {"anchored": False, "lines": len(lines), "fit_error": round(err / books, 3)}
            continue
        if key == "corners":
            mh, ma, k, s1 = stats["corners"]
            stats["corners"] = (mh * f, ma * f, k, s1)
        else:
            for s in ("yellows", "reds"):
                a, b, k, s1 = stats[s]
                stats[s] = (a * f, b * f, k, s1)
        report[key] = {"anchored": True, "mean": round(mean, 2), "lines": len(lines),
                       "fit_error": round(err / books, 3)}
    out.stats = {k: v for k, v in stats.items()}
    return out, report
