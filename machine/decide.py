"""Turn research into one decision per fixture, then crown the Pick of the Day.

For each fixture:
  1. market view   = simulation anchored to the bookmakers' prices
  2. Machine view  = the same simulation with the six parameters' adjustments
  3. edge          = Machine probability / market probability - 1
  4. devil's advocate on the strongest candidates:
       - remove one parameter at a time: does the edge survive?
       - halve every adjustment: does the edge survive?
       - is any single weakly-researched parameter carrying the whole case?
  5. gates: research score S, edge, probability band, survives the challenge
"""
from __future__ import annotations

import copy
import math

import numpy as np

from .config import GATES, SIMULATIONS
from .parameters import combine, research_score
from .simulate import MatchExpectation, settle, simulate

STAT_KEYS = {"corners": ("corners_h", "corners_a"), "yellows": ("yellows", "yellows"),
             "shots": (None, None), "sot": (None, None), "fouls": (None, None)}


def apply_adj(base: MatchExpectation, adj: dict, scale: float = 1.0) -> MatchExpectation:
    e = copy.deepcopy(base)
    e.lam_h *= math.exp(scale * adj.get("goals_h", 0.0))
    e.lam_a *= math.exp(scale * adj.get("goals_a", 0.0))
    st = dict(e.stats)
    if "yellows" in st and "yellows" in adj:
        mh, ma, k, s1 = st["yellows"]
        f = math.exp(scale * adj["yellows"])
        st["yellows"] = (mh * f, ma * f, k, s1)
    # more goals expected -> more shots/SOT/corners for that side, mildly
    for stat in ("shots", "sot", "corners"):
        if stat in st:
            mh, ma, k, s1 = st[stat]
            st[stat] = (mh * math.exp(0.5 * scale * adj.get("goals_h", 0)),
                        ma * math.exp(0.5 * scale * adj.get("goals_a", 0)), k, s1)
    e.stats = st
    return e


def evaluate_fixture(dossier: dict, results: dict, catalog: list[dict], weights: dict,
                     gates: dict = GATES, licences=("licensed",)) -> dict:
    S = research_score(results, weights)
    total, contrib = combine(results)
    anchored: MatchExpectation = dossier["anchored"]
    seed = int(dossier["fixture_id"]) % (2 ** 31)
    F_mkt = simulate(anchored, SIMULATIONS, seed)
    F_adj = simulate(apply_adj(anchored, total), SIMULATIONS, seed)  # common random numbers
    fair = dossier.get("fair", {})
    quotes = dossier.get("quotes", {})

    cands, ghosts, fallback = [], [], []
    for e in catalog:
        if "rule" not in e or e["licence"] == "locked":
            continue
        p_adj_sim, push = settle(F_adj, e["rule"])
        p_mkt_sim = settle(F_mkt, e["rule"])[0]
        if p_mkt_sim <= 0.01 or p_adj_sim <= 0:
            continue
        # The edge is ONLY what the evidence changes: same simulation with and
        # without the parameters' adjustments. It is then applied to the
        # bookmakers' own fair price where one exists, so differences between
        # our model and the market's structure never count as an edge.
        edge = p_adj_sim / p_mkt_sim - 1
        p_mkt = fair.get(e["id"], p_mkt_sim)
        p_adj = min(p_mkt * (1 + edge), 0.995)
        row = {"id": e["id"], "market": e["market"], "selection": e["selection"],
               "licence": e["licence"], "p": round(p_adj, 4), "p_market": round(p_mkt, 4),
               "push": round(push, 4), "edge": round(edge, 4),
               "priced": e["id"] in quotes}
        in_band = gates["min_probability"] <= p_adj <= gates["max_probability"]
        if in_band and row["priced"] and e["licence"] in licences:
            fallback.append(row)
        if in_band and edge > 0:
            # only selections the bookmakers actually price can be picked;
            # the rest are tracked as ghost picks to learn from
            playable = e["licence"] in licences and row["priced"]
            (cands if playable else ghosts).append(row)

    # rank by a provisional conviction, then challenge the top few
    for c in cands:
        c["conviction"] = c["edge"] * math.sqrt(c["p"]) * (1.1 if c["priced"] else 1.0)
    cands.sort(key=lambda c: c["conviction"], reverse=True)
    if not cands and fallback:  # always pick: closest to fair value
        best_fb = max(fallback, key=lambda c: (c["edge"], c["p"]))
        best_fb["conviction"] = best_fb["edge"] * math.sqrt(best_fb["p"])
        cands = [best_fb]
    top = cands[:5]
    rules = {e["id"]: e["rule"] for e in catalog if "rule" in e}

    mkt_sim = {c["id"]: settle(F_mkt, rules[c["id"]])[0] for c in top}
    challenged = []
    for c in top:
        rule = rules[c["id"]]
        against, drivers = [], []
        for name in contrib:
            reduced = {k: total[k] - contrib[name].get(k, 0) for k in total}
            F = simulate(apply_adj(anchored, reduced), SIMULATIONS, seed)
            e_wo = settle(F, rule)[0] / mkt_sim[c["id"]] - 1
            share = (c["edge"] - e_wo) / c["edge"] if c["edge"] else 0
            drivers.append((name, share))
            if e_wo <= 0 and results[name].coverage < 0.5:
                against.append(f"The case leans on {name}, which has thin data "
                               f"({results[name].coverage:.0%} coverage)")
            if share < -0.25:
                against.append(f"{name.capitalize()} points the other way")
        F_half = simulate(apply_adj(anchored, total, 0.5), SIMULATIONS, seed)
        e_half = settle(F_half, rule)[0] / mkt_sim[c["id"]] - 1
        if e_half <= 0:
            against.append("The edge disappears if the evidence is only half as strong as the Machine thinks")
        if not c["priced"]:
            against.append("No bookmaker price for this exact selection: compared against the Machine's market-anchored estimate")
        lose = 1 - c["p"] - c["push"]
        against.append(f"Even if everything is right, it loses about {lose:.0%} of the time")
        c["drivers"] = sorted(drivers, key=lambda x: -x[1])
        c["against"] = against
        fatal = sum(1 for a in against if a.startswith(("The case leans", "The edge disappears")))
        c["survives"] = fatal == 0
        c["conviction"] = round(c["conviction"] * (S / 100) * (1 if c["survives"] else 0.3), 5)
        challenged.append(c)
    challenged.sort(key=lambda c: c["conviction"], reverse=True)

    decision = {"research_score": round(S, 1),
                "parameters": {n: {"score": round(r.score, 1), "coverage": round(r.coverage, 2),
                                   "evidence": r.evidence} for n, r in results.items()},
                "adjustments": {k: round(v, 4) for k, v in total.items()},
                "candidates_considered": len(cands), "ghost_picks": sorted(ghosts, key=lambda g: -g["edge"])[:5]}
    best = challenged[0] if challenged else None
    reasons = []
    if S < gates["min_research_score"]:
        reasons.append(f"Research strength {S:.0f} is below the bar of {gates['min_research_score']:.0f}")
    if not best:
        reasons.append("No selection where the Machine disagrees with the market in a playable odds range")
    else:
        if best["edge"] < gates["min_edge"]:
            reasons.append(f"Best edge is only {best['edge']:.1%} (needs {gates['min_edge']:.0%})")
        if not best["survives"]:
            reasons.append("The strongest candidate did not survive the devil's advocate")
    if not best:
        decision.update(verdict="NO BET", reasons=reasons)
        return decision
    # The owner wants a pick for every fixture. Picks that clear every gate
    # are "Strong"; the rest are "Lean", with the reasons kept visible.
    fair_odds = (1 - best["push"]) / best["p"]
    best["min_odds"] = round(fair_odds * (1 + gates["odds_safety_margin"]), 2)
    tier = "Lean" if reasons else "Strong"
    decision.update(verdict="PICK", tier=tier, pick=best, reasons=reasons,
                    thesis=[r for r in sum((results[n].evidence for n, s in best.get("drivers", []) if s > 0.15), [])
                            if not r.startswith(("Weather is no factor", "Lineups not confirmed"))][:4])
    return decision


def pick_of_the_day(decisions: list[dict]) -> int | None:
    """Strongest Strong pick; if none, the strongest Lean."""
    picks = [(d.get("tier") == "Strong", d["pick"]["conviction"], i)
             for i, d in enumerate(decisions) if d["verdict"] == "PICK"]
    return max(picks)[2] if picks else None
