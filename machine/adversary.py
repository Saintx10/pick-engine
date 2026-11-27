"""100,000 futures and the adversary.

The story the Machine believes: the market's expected goals, blended with
its own brain's expectation by the trust the brain has EARNED on blind
seasons (w = 0 where it hasn't). Corners and cards come from bookmaker lines
when they exist, else from the own brain.

It never trusts that clean run. It re-runs the match in hostile branches and
keeps, for every market, the WORST probability it saw:
- each side's key scorer removed from the XI
- a stricter and a softer referee (cards +/-20%)
- finishing variance: both teams score 8% more / 8% less
- the favourite 8% stronger / 8% weaker
- corners and cards 10% higher / lower
- its own brain trusted only half as much as it has earned (if it has a
  view): "what if I am fooling myself". A pick that leans on the Machine's
  own judgment must still hold with half that judgment.
"""
from __future__ import annotations

import copy
import math

from .simulate import DEFAULT_STATS, MatchExpectation

N = 100_000
STRETCH = 0.08


def blend(market: MatchExpectation, own: MatchExpectation | None, w: float) -> MatchExpectation:
    e = copy.deepcopy(market)
    if own is not None and w > 0:
        e.lam_h = math.exp((1 - w) * math.log(market.lam_h) + w * math.log(own.lam_h))
        e.lam_a = math.exp((1 - w) * math.log(market.lam_a) + w * math.log(own.lam_a))
    return e


def _scale_stats(e: MatchExpectation, keys: tuple, f: float) -> MatchExpectation:
    e = copy.deepcopy(e)
    st = {**DEFAULT_STATS, **(e.stats or {})}
    for k in keys:
        a, b, kk, s = st[k]
        st[k] = (a * f, b * f, kk, s)
    e.stats = st
    return e


def branches(market: MatchExpectation, art: dict, x: dict, key_share: dict) -> dict[str, MatchExpectation]:
    """art = {"own": the own brain's MatchExpectation or None, "w": earned trust}."""
    own, w = (art or {}).get("own"), float((art or {}).get("w") or 0.0)
    base = blend(market, own, w)
    out = {"story": base}
    if own is not None and w > 0:
        out["own brain half-trusted"] = blend(market, own, 0.5 * w)
    for side, attr in (("home", "lam_h"), ("away", "lam_a")):
        sh = key_share.get(side, 0.0)
        if sh > 0.05:
            e = copy.deepcopy(base)
            setattr(e, attr, getattr(e, attr) * (1 - 0.6 * sh))
            out[f"{side} key scorer out"] = e
    out["stricter referee"] = _scale_stats(base, ("yellows", "reds"), 1.2)
    out["softer referee"] = _scale_stats(base, ("yellows", "reds"), 0.8)
    for name, f in (("hot finishing", 1.08), ("cold finishing", 0.92)):
        e = copy.deepcopy(base); e.lam_h *= f; e.lam_a *= f; out[name] = e
    for name, s in (("favourite stronger", STRETCH), ("favourite weaker", -STRETCH)):
        e = copy.deepcopy(base)
        tot = e.lam_h + e.lam_a
        if e.lam_h >= e.lam_a:
            e.lam_h *= math.exp(s); e.lam_a *= math.exp(-s)
        else:
            e.lam_a *= math.exp(s); e.lam_h *= math.exp(-s)
        k = tot / (e.lam_h + e.lam_a); e.lam_h *= k; e.lam_a *= k
        out[name] = e
    out["more corners and cards"] = _scale_stats(base, ("corners", "yellows", "reds"), 1.1)
    out["fewer corners and cards"] = _scale_stats(base, ("corners", "yellows", "reds"), 0.9)
    return out
