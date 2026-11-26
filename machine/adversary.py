"""100,000 futures and the adversary.

Each fixture is simulated 100,000 times (vectorised NumPy, common random
numbers across branches so differences are real, not noise). The Machine
never trusts the clean run: it re-runs the match in hostile branches and
keeps, for every market, the WORST probability it saw.

Branches
- every data feed cut out, one at a time (its signals treated as unknown)
- each side's key scorer removed from the XI
- a stricter and a softer referee (cards +/-20%)
- finishing variance: both teams score 8% more / 8% less
- the market favourite 8% stronger / 8% weaker
- corners and cards 10% higher / lower

Relevant  = some priced market (odds >= 1.50, audited, calibrated) whose
            worst-case probability beats the no-vig price by the verified
            margin. Everything else is Irrelevant and dropped in silence.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from .relational import GROUPS, multiplier
from .simulate import DEFAULT_STATS, MatchExpectation, simulate
from .story import probs

N = 100_000
MIN_ODDS = 1.50
STRETCH = 0.08


def expectation(market: MatchExpectation, art: dict, x: dict, drop: set = frozenset()) -> MatchExpectation:
    e = copy.deepcopy(market)
    e.lam_h *= multiplier(art, x["home"], drop)
    e.lam_a *= multiplier(art, x["away"], drop)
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
    base = expectation(market, art, x)
    out = {"story": base}
    feeds = {GROUPS[k] for k in art["signals"] if any(abs(float(x[s].get(k, 0) or 0)) > 0 for s in ("home", "away"))}
    for g in sorted(feeds):
        out[f"without {g}"] = expectation(market, art, x, {g})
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


def run(market: MatchExpectation, art: dict, x: dict, key_share: dict, catalog: list[dict],
        n: int = N, seed: int = 11) -> dict:
    """-> base probabilities, worst-case probabilities (and which branch), the base simulation."""
    br = branches(market, art, x, key_share)
    base_F = None
    worst, base_p, worst_branch = {}, {}, {}
    for name, e in br.items():
        F = simulate(e, n=n, seed=seed)
        P = probs(F, catalog)
        if name == "story":
            base_F, base_p = F, P
        for k, (pw, pu) in P.items():
            v = pw / max(1 - pu, 1e-9)
            if k not in worst or v < worst[k]:
                worst[k], worst_branch[k] = v, name
    base = {k: pw / max(1 - pu, 1e-9) for k, (pw, pu) in base_p.items()}
    return {"base": base, "worst": worst, "worst_branch": worst_branch, "F": base_F,
            "branches": list(br), "lam": (br["story"].lam_h, br["story"].lam_a)}


def classify(sim: dict, no_vig: dict, quotes: dict, catalog: dict, margin: float, allowed: set) -> dict:
    """Relevant only if worst case beats the stripped price by the verified margin."""
    best = None
    for cid, p_nv in no_vig.items():
        q = quotes.get(cid)
        if cid not in sim["worst"] or cid not in allowed or not q:
            continue
        odds = q["median"]
        if odds < MIN_ODDS:
            continue
        edge = sim["worst"][cid] - p_nv
        if edge >= margin and (best is None or edge > best["edge"]):
            e = catalog[cid]
            best = {"id": cid, "market": e["market"], "selection": e["selection"], "p_worst": round(sim["worst"][cid], 4),
                    "p_base": round(sim["base"][cid], 4), "p_novig": round(p_nv, 4), "edge": round(edge, 4),
                    "odds_seen": odds, "branch": sim["worst_branch"][cid],
                    "min_odds": round(max(MIN_ODDS, 1 / max(sim["worst"][cid] - margin, 1e-6)), 2)}
    return {"classification": "RELEVANT" if best else "IRRELEVANT", "pick": best}
