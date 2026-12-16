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


def predicted_scores(F: dict, top: int = 3) -> list[dict]:
    """The match's own score first, then the likeliest others.

    16 Dec (Michael): the plain most-played score made 1-1 and 1-0 everywhere. Now: keep the result the
    simulations play most often, and among that result's scores close to its top (at least 55 out of every
    100 of the likeliest), take the one this match makes most unusual against an ordinary match (Poisson
    1.45 home, 1.15 away goals). The app works it out the same way from lam (scoreFor in app/index.html)."""
    from scipy.stats import poisson
    hg, ag = np.asarray(F["hg"]), np.asarray(F["ag"])
    key = hg * 100 + ag
    vals, counts = np.unique(key, return_counts=True)
    n = len(key)
    p = counts / n
    h, a = vals // 100, vals % 100
    res = np.sign(h - a)
    side = max((-1, 0, 1), key=lambda r: p[res == r].sum())
    inside = res == side
    best = p[inside].max()
    lift = p * p / (poisson.pmf(h, 1.45) * poisson.pmf(a, 1.15) + 1e-12)
    ok = inside & (p >= 0.55 * best)
    first = int(np.argmax(np.where(ok, lift, -1)))
    rest = [i for i in np.argsort(-counts) if i != first][:top - 1]
    return [{"score": f"{int(h[i])}-{int(a[i])}", "p": round(float(p[i]), 3)} for i in [first, *rest]]


def goalscorers(dossier: dict, lam_h: float, lam_a: float, top: int = 3) -> dict:
    """Top anytime-scorer chances per side from the predicted lineups."""
    from . import players as PL
    out = {}
    for side, lam in (("home", lam_h), ("away", lam_a)):
        L = (dossier.get("lineup") or {}).get(side) or {}
        if not L.get("known"):
            continue
        roster = {p["id"]: p for p in L.get("xi", []) + L.get("bench", [])}
        pred = {"known": True, "xi": L["xi"], "profile": {"players": roster}}
        out[side] = PL.scorers(pred, lam, top=top)
    return out


def plain_why(best: dict, results: dict, dossier: dict, anchored: MatchExpectation, total: dict) -> str:
    """One or two sentences a person would actually use."""
    home, away = dossier["home"]["name"], dossier["away"]["name"]
    adj_h, adj_a = total.get("goals_h", 0.0), total.get("goals_a", 0.0)
    lines = [f"Bookmakers expect about {anchored.lam_h:.1f} goals for {home} and {anchored.lam_a:.1f} for {away}."]
    moves = []
    for team, a in ((home, adj_h), (away, adj_a)):
        if abs(a) >= 0.01:
            moves.append(f"{'more' if a > 0 else 'fewer'} goals for {team} ({math.exp(a) - 1:+.0%})")
    top = [n for n, sh in best.get("drivers", []) if sh > 0.15][:2]
    why = {"context": "where the teams are in the season", "performance": "how the teams have really been playing",
           "squad": "who is missing", "tactical": "how the two styles meet", "external": "rest, weather and the referee",
           "market": "the betting market"}
    if moves:
        lines.append("The Machine's research points to " + " and ".join(moves) +
                     (", mostly because of " + " and ".join(why[t] for t in top) if top else "") + ".")
    else:
        lines.append("The research finds nothing the market has missed, so this is the closest to fair value.")
    lines.append(f"It wins about {best['p']:.0%} of the time; only worth it at {best['min_odds']} or better.")
    return " ".join(lines)


def evaluate_fixture(dossier: dict, results: dict, catalog: list[dict], weights: dict,
                     gates: dict = GATES, licences=("licensed",), focus: dict | None = None) -> dict:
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
        if "rule" not in e or e["licence"] == "locked" or e["rule"].get("player_slot"):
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
               "p_market_sim": round(p_mkt_sim, 4), "priced": e["id"] in quotes}
        fair_odds_row = (1 - push) / p_adj if p_adj > 0 else 99
        in_band = (gates["min_probability"] <= p_adj <= gates["max_probability"]
                   and fair_odds_row >= gates.get("min_pick_odds", 1.30))
        if in_band and row["priced"] and e["licence"] in licences:
            fallback.append(row)
        if in_band and edge > 0:
            # only selections the bookmakers actually price can be picked;
            # the rest are tracked as ghost picks to learn from
            playable = e["licence"] in licences and row["priced"]
            (cands if playable else ghosts).append(row)

    # rank by a provisional conviction, then challenge the top few. The
    # Machine's own track record per league and market scales conviction,
    # so it leans into what it actually beats.
    focus = focus or {}
    f_league = focus.get("league", {}).get(dossier.get("league_code") or "EUR", 1.0)
    f_market = focus.get("market", {})
    for c in cands:
        c["focus"] = round(f_league * f_market.get(c["market"], 1.0), 3)
        c["conviction"] = c["edge"] * math.sqrt(c["p"]) * (1.1 if c["priced"] else 1.0) * c["focus"]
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

    lam_h_adj = anchored.lam_h * math.exp(total.get("goals_h", 0.0))
    lam_a_adj = anchored.lam_a * math.exp(total.get("goals_a", 0.0))
    decision = {"research_score": round(S, 1),
                "prediction": {"expected_goals": [round(lam_h_adj, 2), round(lam_a_adj, 2)],
                               "scores": predicted_scores(F_adj),
                               "scorers": goalscorers(dossier, lam_h_adj, lam_a_adj)},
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
        from .config import PROVEN_PARAMETERS
        unproven = sum(max(sh, 0) for n, sh in best.get("drivers", []) if n not in PROVEN_PARAMETERS)
        proven = sum(max(sh, 0) for n, sh in best.get("drivers", []) if n in PROVEN_PARAMETERS)
        if unproven > proven:
            reasons.append("Most of the edge comes from injuries, weather or rest, signals not yet proven on "
                           "history (and the bookmakers already price known injuries)")
    if not best:
        decision.update(verdict="NO BET", reasons=reasons)
        return decision
    # The owner wants a pick for every fixture. Picks that clear every gate
    # are "Strong"; the rest are "Lean", with the reasons kept visible.
    fair_odds = (1 - best["push"]) / best["p"]
    best["min_odds"] = round(fair_odds * (1 + gates["odds_safety_margin"]), 2)
    tier = "Lean" if reasons else "Strong"
    best["why"] = plain_why(best, results, dossier, anchored, total)
    decision.update(verdict="PICK", tier=tier, pick=best, reasons=reasons,
                    thesis=[r for r in sum((results[n].evidence for n, s in best.get("drivers", []) if s > 0.15), [])
                            if not r.startswith(("Weather is no factor", "Lineups not confirmed"))][:4])
    return decision


def accumulator(decisions: list[dict], max_legs: int = 6, min_legs: int = 2) -> dict | None:
    """Accumulator from the day's picks: one leg per match (so legs are
    independent), Strong picks first, only legs with a real edge and a
    reasonable chance, at most six."""
    legs = []
    for i, d in enumerate(decisions):
        if d.get("verdict") != "PICK":
            continue
        p = d["pick"]
        if "p_robust" in p:
            if p["p_robust"] >= 0.68:
                legs.append((d.get("tier") == "Strong", p["p_robust"], i))
        elif p["edge"] > 0 and p["p"] >= 0.45:
            legs.append((d.get("tier") == "Strong", p["conviction"], i))
    legs.sort(reverse=True)
    legs = legs[:max_legs]
    if len(legs) < min_legs:
        return None
    idx = [i for _, _, i in legs]
    chance = float(np.prod([decisions[i]["pick"]["p"] for i in idx]))
    min_odds = float(np.prod([decisions[i]["pick"]["min_odds"] for i in idx]))
    return {"legs": idx, "chance": round(chance, 4), "min_odds": round(min_odds, 2),
            "fair_odds": round(1 / chance, 2) if chance else None}


def pick_of_the_day(decisions: list[dict]) -> int | None:
    """Strongest Strong pick; if none, the strongest Lean."""
    picks = [(d.get("tier") == "Strong", d["pick"]["conviction"], i)
             for i, d in enumerate(decisions) if d["verdict"] == "PICK"]
    return max(picks)[2] if picks else None


# --------------------------------------------------------------- v2: story
SHARP = {"min_edge": 0.08, "min_p": 0.30, "max_p": 0.75}


def sharp_pick(value_decision: dict) -> dict | None:
    """The old 'value' method as a strict feature: only when every gate is
    passed, the selection has a real bookmaker price and the edge is big."""
    p = value_decision.get("pick")
    if not p or value_decision.get("tier") != "Strong":
        return None
    if not p.get("priced") or p["edge"] < SHARP["min_edge"] or not (SHARP["min_p"] <= p["p"] <= SHARP["max_p"]):
        return None
    return {k: p[k] for k in ("id", "market", "selection", "p", "p_market", "edge", "min_odds", "why") if k in p}


GOAL_VARS = {"hg", "ag", "tg", "hg1", "ag1", "tg1", "hg2", "ag2", "tg2"}
ORDER_VARS = {"mlh", "mla", "trh", "tra", "fg", "fgm", "lg", "fg1", "fg2", "runh", "runa"}
CARD_VARS = {"hbk", "abk", "bk", "bk1", "hbk1", "abk1", "bp", "bp1", "hbp", "abp", "cd", "cd1", "cd2",
             "rd", "rd1", "hr", "ar", "hr1", "ar1", "fb", "fb1"}
_AUDIT = None


def audited() -> set:
    """Market ids that passed the timeline audit (data/state/market_audit.json)."""
    global _AUDIT
    if _AUDIT is None:
        import json
        from pathlib import Path
        p = Path(__file__).resolve().parents[1] / "data" / "state" / "market_audit.json"
        _AUDIT = {k for k, v in json.loads(p.read_text()).items() if v.get("pass")} if p.exists() else set()
    return _AUDIT


def eligible(e: dict, vars_: set, d: dict, licences=("licensed",)) -> bool:
    """Which markets the story may pick from, and on what evidence:
    - goals (full time / halves): verified by the 2025/26 backtest
    - goal order and timing (1UP, next goal, Xth goal...): passed the audit on
      4,585 real match timelines
    - cards: passed that audit, and only when the bookmakers' card line anchors
      this fixture's expected cards
    - corners: total-corner markets, only when the bookmakers' corner line
      anchors this fixture; team corners also need a domestic team model"""
    anch = d.get("stat_anchor") or {}
    if vars_ <= GOAL_VARS:
        return e["licence"] in licences
    if vars_ <= GOAL_VARS | ORDER_VARS:
        return e["id"] in audited()
    if vars_ <= GOAL_VARS | CARD_VARS:
        return e["id"] in audited() and anch.get("cards", {}).get("anchored", False)
    if vars_ <= {"tc"}:
        return anch.get("corners", {}).get("anchored", False)
    if vars_ <= {"tc", "hc", "ac"}:
        return anch.get("corners", {}).get("anchored", False) and d.get("base_source") != "elo" \
            and bool(d.get("league_code"))
    return False


def evaluate(dossier: dict, results: dict, catalog: list[dict], weights: dict,
             gates: dict = GATES, licences=("licensed",), focus: dict | None = None) -> dict:
    """Main pick = the match story (most likely outcome that survives every
    challenge, from any market). The old value analysis runs alongside and
    only surfaces as a Sharp pick when it is genuinely sure."""
    from .story import story_pick
    value = evaluate_fixture(dossier, results, catalog, weights, gates, licences, focus)
    total, contrib = combine(results)
    anchored: MatchExpectation = dossier["anchored"]
    # only markets the backtest verified: those settled by full-time and
    # half-time scores (goal-order markets like 1UP wait for their licence)
    import re as _re
    playable = [e for e in catalog if "rule" in e and e["licence"] != "locked"
                and eligible(e, set(_re.findall(r"[a-z_][a-z_0-9]*", e["rule"]["win"] + e["rule"].get("push", ""))),
                             dossier, licences)]
    seed = int(dossier["fixture_id"]) % (2 ** 31)
    best = story_pick(anchored, total, contrib, playable, dossier.get("fair", {}), n=SIMULATIONS, seed=seed)
    out = dict(value)
    out["sharp"] = sharp_pick(value)
    out.pop("ghost_picks", None)
    out["ghost_picks"] = value.get("ghost_picks", [])
    if not best:
        return out  # keep the value decision if nothing qualifies
    S = value["research_score"]
    reasons = []
    if S < gates["min_research_score"]:
        reasons.append(f"Research strength {S:.0f} is below the bar of {gates['min_research_score']:.0f}")
    if best["p_robust"] < 0.70:
        reasons.append(f"In its weakest test ({best['weakest_case']}) it lands only {best['p_robust']:.0%}")
    lose = 1 - best["p"] - best["push"]
    best["against"] = [f"Weakest test: {best['weakest_case']}, where it still lands {best['p_robust']:.0%}",
                       f"Even if the story is right, it loses about {lose:.0%} of the time"]
    if not best["priced"]:
        best["against"].append("No bookmaker price for this exact selection in the data: "
                               "check SportyBet's odds against the minimum")
    best["conviction"] = best["p_robust"]
    best["drivers"] = []
    home, away = dossier["home"]["name"], dossier["away"]["name"]
    lam_h = anchored.lam_h * math.exp(total.get("goals_h", 0.0))
    lam_a = anchored.lam_a * math.exp(total.get("goals_a", 0.0))
    moves = [f"{'more' if a > 0 else 'fewer'} goals for {t} ({math.exp(a) - 1:+.0%})"
             for t, a in ((home, total.get("goals_h", 0.0)), (away, total.get("goals_a", 0.0))) if abs(a) >= 0.01]
    best["why"] = (f"The Machine's story: about {lam_h:.1f} goals for {home} and {lam_a:.1f} for {away}"
                   + (f" ({' and '.join(moves)} versus the bookmakers)" if moves else ", in line with the bookmakers")
                   + f". It tested the story 7 ways and this pick landed at least {best['p_robust']:.0%} of the time "
                   f"in every test. Most likely {best['p']:.0%}. Only worth it at {best['min_odds']} or better.")
    out.update(verdict="PICK", tier="Lean" if reasons else "Strong", pick=best, reasons=reasons,
               thesis=[t for t in value.get("thesis", [])][:3])
    return out
