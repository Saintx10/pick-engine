"""Match-story picking: the most likely outcome that survives every challenge.

1. Story      the market-anchored expectation, moved by the six parameters
2. Challenges the same story re-run under alternative assumptions:
                 - each parameter's evidence removed, one at a time
                 - all evidence at half strength
                 - the favourite sharper than expected, and weaker
3. Robust     each selection's WORST chance across all those scenarios
4. Eligible   any market in the catalog (no fixed list), when:
                 - its robust chance prices it at the minimum odds or above
                 - the evidence does not make it worse than the market's price
5. Pick       the eligible selection with the highest robust chance
"""
from __future__ import annotations

import copy
import math

import numpy as np

from .simulate import DEFAULT_STATS, MatchExpectation, simulate

MIN_ODDS = 1.40          # robust chance must price at 1.40 or more
MAX_WORSE = 0.02         # may be at most 2% (relative) worse than the market
STRETCH = 0.08           # favourite sharper / weaker scenario size


_COMPILED: dict = {}


def _rule(rule: dict):
    key = (rule["win"], rule.get("push"))
    if key not in _COMPILED:
        _COMPILED[key] = (compile(rule["win"], "<win>", "eval"),
                          compile(rule["push"], "<push>", "eval") if "push" in rule else None)
    return _COMPILED[key]


def probs(F: dict, catalog: list[dict]) -> dict:
    """Win and refund chance of every selection under one simulation."""
    env = {"__builtins__": {}}
    out = {}
    for e in catalog:
        if e["rule"].get("player_slot"):
            continue  # per-player markets are priced by machine.funnel.price
        w, p = _rule(e["rule"])
        win = np.asarray(eval(w, env, F), bool)
        push = np.asarray(eval(p, env, F), bool) if p is not None else np.zeros_like(win)
        out[e["id"]] = (float((win & ~push).mean()), float(push.mean()))
    return out


def _apply(base: MatchExpectation, adj: dict, scale: float = 1.0, stretch: float = 0.0) -> MatchExpectation:
    e = copy.deepcopy(base)
    e.lam_h *= math.exp(scale * adj.get("goals_h", 0.0))
    e.lam_a *= math.exp(scale * adj.get("goals_a", 0.0))
    if stretch:  # sharpen (+) or soften (-) the favourite, keeping total goals
        fav_home = e.lam_h >= e.lam_a
        tot = e.lam_h + e.lam_a
        if fav_home:
            e.lam_h *= math.exp(stretch); e.lam_a *= math.exp(-stretch)
        else:
            e.lam_a *= math.exp(stretch); e.lam_h *= math.exp(-stretch)
        k = tot / (e.lam_h + e.lam_a)
        e.lam_h *= k; e.lam_a *= k
    return e


def scenarios(anchored: MatchExpectation, total: dict, contrib: dict) -> dict:
    sc = {"story": _apply(anchored, total)}
    for name, c in contrib.items():
        reduced = {k: total[k] - c.get(k, 0.0) for k in total}
        sc[f"without {name}"] = _apply(anchored, reduced)
    sc["half evidence"] = _apply(anchored, total, 0.5)
    sc["favourite sharper"] = _apply(anchored, total, 1.0, STRETCH)
    sc["favourite weaker"] = _apply(anchored, total, 1.0, -STRETCH)
    # corners/cards/shots: 10% more or fewer than expected (goals are drawn
    # first from the same seed, so goal markets are unaffected)
    for name, f in (("more corners and cards", 1.10), ("fewer corners and cards", 0.90)):
        e = _apply(anchored, total)
        e.stats = {k: (v[0] * f, v[1] * f, v[2], v[3]) for k, v in {**DEFAULT_STATS, **(e.stats or {})}.items()}
        sc[name] = e
    return sc


def story_pick(anchored: MatchExpectation, total: dict, contrib: dict, catalog: list[dict],
               fair: dict | None = None, n: int = 20000, seed: int = 1,
               min_odds: float = MIN_ODDS) -> dict | None:
    fair = fair or {}
    market = probs(simulate(anchored, n, seed), catalog)
    runs = {name: probs(simulate(e, n, seed), catalog) for name, e in scenarios(anchored, total, contrib).items()}
    best = None
    for e in catalog:
        sid = e["id"]
        p_story, push = runs["story"][sid]
        worst_name, (p_worst, _) = min(((k, v[sid]) for k, v in runs.items()), key=lambda kv: kv[1][0])
        if p_worst <= 0:
            continue
        p_mkt_sim = market[sid][0]
        p_mkt = fair.get(sid, p_mkt_sim)
        # evidence must not make this worse than the market prices it
        if p_mkt_sim > 0 and p_story / p_mkt_sim - 1 < -MAX_WORSE:
            continue
        fair_odds = (1 - push) / p_worst
        if fair_odds < min_odds:
            continue
        edge = p_story / p_mkt_sim - 1 if p_mkt_sim else 0.0
        cand = {"id": sid, "market": e["market"], "selection": e["selection"], "p": round(p_story, 4),
                "p_robust": round(p_worst, 4), "weakest_case": worst_name, "p_market": round(p_mkt, 4),
                "p_market_sim": round(p_mkt_sim, 4), "edge": round(edge, 4), "push": round(push, 4),
                "priced": sid in fair, "min_odds": round(max(fair_odds * 1.02, min_odds), 2)}
        key = (p_worst, edge)
        if best is None or key > best[0]:
            best = (key, cand)
    return best[1] if best else None
