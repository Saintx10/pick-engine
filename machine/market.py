"""Statistical & Market Intelligence: read bookmaker odds, strip the
margin, anchor the goal model to the market, and map odds onto catalog
selections."""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
from scipy.optimize import minimize

from .models import goal_probs
from .simulate import MatchExpectation

# API-Football bet name -> function(value) -> catalog selection id (or None)
def _ou(prefix):
    def f(v):
        m = re.fullmatch(r"(Over|Under)\s+([\d.]+)", v.strip())
        return f"{prefix}-{m.group(1).lower()}-{m.group(2).replace('.', '-')}" if m else None
    return f


def _simple(prefix, values):
    return lambda v: f"{prefix}-{values[v]}" if v in values else None


HDA = {"Home": "home", "Draw": "draw", "Away": "away"}
YN = {"Yes": "yes", "No": "no"}
BET_MAP = {
    "Match Winner": _simple("1x2", HDA),
    "Goals Over/Under": _ou("over-under"),
    "Both Teams Score": _simple("gg-ng", YN),
    "Double Chance": _simple("double-chance", {"Home/Draw": "home-or-draw",
                                               "Home/Away": "home-or-away",
                                               "Draw/Away": "draw-or-away"}),
    "First Half Winner": _simple("1st-half-1x2", HDA),
    "Second Half Winner": _simple("2nd-half-1x2", HDA),
    "Goals Over/Under First Half": _ou("1st-half-over-under"),
    "Goals Over/Under - Second Half": _ou("2nd-half-total"),
    "Total - Home": _ou("home-o-u"),
    "Total - Away": _ou("away-o-u"),
    "Draw No Bet": _simple("draw-no-bet", {"Home": "home", "Away": "away"}),
    "Odd/Even": _simple("odd-even", {"Odd": "odd", "Even": "even"}),
    "Clean Sheet - Home": _simple("home-team-clean-sheet", YN),
    "Clean Sheet - Away": _simple("away-team-clean-sheet", YN),
    "Both Teams Score - First Half": _simple("1st-half-gg-ng", YN),
    "Both Teams To Score - Second Half": _simple("2nd-half-gg-ng", YN),
    "Highest Scoring Half": _simple("highest-scoring-half", {"1st Half": "1st-half",
                                                              "2nd Half": "2nd-half",
                                                              "Draw": "equal"}),
    "Corners Over Under": _ou("corners-over-under"),
    "Cards Over/Under": _ou("bookings-over-under"),
    "Exact Score": lambda v: "correct-score-" + v.replace(":", "-") if re.fullmatch(r"\d:\d", v) else None,
    "HT/FT Double": lambda v: "halftime-fulltime-" + v.lower().replace("/", "-") if "/" in v else None,
}


def parse_odds(odds_response: list) -> dict:
    """-> {catalog_id: {"best": best odds, "median": median, "books": n}}"""
    quotes = defaultdict(list)
    for item in odds_response:
        for bk in item.get("bookmakers", []):
            for bet in bk.get("bets", []):
                fn = BET_MAP.get(bet.get("name"))
                if not fn:
                    continue
                for v in bet.get("values", []):
                    cid = fn(str(v.get("value")))
                    try:
                        odd = float(v.get("odd"))
                    except (TypeError, ValueError):
                        continue
                    if cid and odd > 1.0:
                        quotes[cid].append(odd)
    return {k: {"best": max(v), "median": float(np.median(v)), "books": len(v)}
            for k, v in quotes.items()}


def fair_probs(quotes: dict, ids: list[str]) -> dict | None:
    """De-margined probabilities for a complete set of outcomes."""
    if not all(i in quotes for i in ids):
        return None
    inv = np.array([1 / quotes[i]["median"] for i in ids])
    return dict(zip(ids, inv / inv.sum()))


def market_probs(quotes: dict) -> dict:
    """Fair probabilities for every complete market we can de-margin."""
    out = {}
    groups = defaultdict(list)
    for cid in quotes:
        m = re.match(r"(.*)-(over|under)-([\d-]+)$", cid)
        if m:
            groups[(m.group(1), m.group(3))].append(cid)
    for (pre, line), ids in groups.items():
        fp = fair_probs(quotes, sorted(ids))
        if fp and len(ids) == 2:
            out.update(fp)
    sets = [["1x2-home", "1x2-draw", "1x2-away"], ["gg-ng-yes", "gg-ng-no"],
            ["1st-half-1x2-home", "1st-half-1x2-draw", "1st-half-1x2-away"],
            ["2nd-half-1x2-home", "2nd-half-1x2-draw", "2nd-half-1x2-away"],
            ["odd-even-odd", "odd-even-even"], ["draw-no-bet-home", "draw-no-bet-away"],
            ["home-team-clean-sheet-yes", "home-team-clean-sheet-no"],
            ["away-team-clean-sheet-yes", "away-team-clean-sheet-no"],
            ["1st-half-gg-ng-yes", "1st-half-gg-ng-no"]]
    for s in sets:
        fp = fair_probs(quotes, s)
        if fp:
            out.update(fp)
    return out


def anchor_goals(fair: dict, rho: float, half1: float, prior: tuple[float, float]) -> tuple[MatchExpectation, float]:
    """Find (lam_h, lam_a) whose Dixon-Coles prices best match the market's
    1X2 and over/under 2.5. Returns the expectation and the fit error."""
    targets = {}
    for k_cat, k_mod in (("1x2-home", "home"), ("1x2-away", "away"),
                         ("over-under-over-2-5", "over25"), ("gg-ng-yes", "btts")):
        if k_cat in fair:
            targets[k_mod] = fair[k_cat]
    if len(targets) < 2:
        return MatchExpectation(*prior, rho=rho, goal_1h_share=half1), float("nan")

    def loss(x):
        e = MatchExpectation(float(np.exp(x[0])), float(np.exp(x[1])), rho=rho)
        p = goal_probs(e)
        return sum((np.log(p[k] / (1 - p[k])) - np.log(v / (1 - v))) ** 2 for k, v in targets.items())

    x0 = np.log(np.maximum(prior, 0.2))
    res = minimize(loss, x0, method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-8})
    lh, la = np.exp(res.x)
    return MatchExpectation(float(lh), float(la), rho=rho, goal_1h_share=half1), float(res.fun)
