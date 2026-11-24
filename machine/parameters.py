"""The six parameters. Each one researches the fixture and returns:
  score      R_i, 0-100: strength of the research (data coverage and how
             well the sources agree), NOT the chance of a bet winning
  coverage   0-1: how much of the data this parameter wanted it actually had
  adj        log-multipliers on expectations, e.g. {"goals_h": -0.04}
  evidence   plain-language findings
Parameters inform one another in combine(): a signal backed by another
parameter keeps full weight, while a lone signal is halved.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


# Signal coefficients measured against closing odds on 5,256 matches
# (2023/24-2025/26, see data/backtest/signal_calibration.json), halved for
# safety. Signals with no reliable effect are 0: the market already has them.
COEF = {"perf_gap": -0.06, "form_gap": 0.0, "finishing_gap": -0.11,
        "late_nothing": -0.04, "late_pressure": 0.0, "xg_gap": 0.0}
# The weekly 'dream' re-estimates these on history and saves them here.
_COEF_FILE = Path(__file__).resolve().parents[1] / "data" / "state" / "coef.json"
if _COEF_FILE.exists():
    COEF.update(json.loads(_COEF_FILE.read_text()).get("coef", {}))


@dataclass
class ParamResult:
    name: str
    score: float
    coverage: float
    adj: dict = field(default_factory=dict)
    evidence: list = field(default_factory=list)


def _clip(x, lo=-0.15, hi=0.15):
    return float(max(lo, min(hi, x)))


def _agreement(signs: list[float]) -> float:
    s = [np.sign(x) for x in signs if abs(x) > 1e-3]
    if len(s) < 2:
        return 0.5
    return abs(sum(s)) / len(s)


# ---------------------------------------------------------------- 1. Context
def context(d: dict) -> ParamResult:
    ev, adj = [], {}
    comp = d["competition"]
    ev.append(f"{comp['name']}, {d.get('round', '')}".strip(", "))
    cov = 0.4
    st = d.get("standings")
    if st:
        cov = 0.9
        for side, key in (("home", "goals_h"), ("away", "goals_a")):
            t = st.get(side)
            if not t:
                continue
            progress = t["played"] / max(st["games_per_team"], 1)
            target = t.get("pressure")  # e.g. 'title', 'europe', 'relegation', None
            # Calibrated on 5,256 matches: late-season sides with nothing to
            # play for score ~4% less than the market expects; pressure itself
            # is already priced, so it only appears as evidence.
            if st.get("kind") == "league phase":  # not calibrated: evidence only
                ev.append(f"{d[side]['name']}: {t['rank']}th in the league phase, {t['points']} pts from {t['played']}"
                          + (f", in the {target} race" if target else ""))
                continue
            if progress >= 0.7 and target is None:
                adj[key] = adj.get(key, 0) + COEF["late_nothing"]
                ev.append(f"{d[side]['name']}: little left to play for ({t['rank']}th, {progress:.0%} of season played)")
            elif target and progress >= 0.5:
                ev.append(f"{d[side]['name']}: in a {target} fight ({t['rank']}th)")
    if comp.get("knockout"):
        ev.append("Knockout tie: game state and caution matter more")
    score = 100 * (0.75 * cov + 0.25 * (1 if st else 0.4))
    return ParamResult("context", score, cov, adj, ev)


# ----------------------------------------------------------- 2. Performance
def performance(d: dict, shrink: float | None = None) -> ParamResult:
    shrink = COEF["perf_gap"] if shrink is None else shrink
    ev, adj = [], {}
    base, mkt = d.get("base"), d.get("anchored")
    form = d.get("form", {})
    cov_hist = d.get("history_coverage", 0.0)
    signals = []
    if base and mkt and d.get("base_source") == "elo":
        # Cross-league ratings: evidence and coverage only. The shift coefficient
        # was calibrated on domestic models, so it is not applied here.
        el = d.get("elo") or {}
        for side, lb, lm in (("home", base.lam_h, mkt.lam_h), ("away", base.lam_a, mkt.lam_a)):
            delta = math.log(lb / lm)
            signals.append(delta)
            if abs(delta) > 0.15:
                ev.append(f"Vigil Elo rates {d[side]['name']} {'higher' if delta > 0 else 'lower'} than the bookmakers do "
                          f"({lb:.2f} vs {lm:.2f} goals)")
        if el:
            ev.append(f"Vigil Elo: {d['home']['name']} {el['home']} v {d['away']['name']} {el['away']}")
    elif base and mkt:
        for side, key, lb, lm in (("home", "goals_h", base.lam_h, mkt.lam_h),
                                  ("away", "goals_a", base.lam_a, mkt.lam_a)):
            delta = math.log(lb / lm)
            adj[key] = _clip(shrink * delta)
            signals.append(delta)
            if abs(delta) > 0.12:
                ev.append(f"Season stats rate {d[side]['name']} {'higher' if delta > 0 else 'lower'} than the bookmakers do "
                          f"({lb:.2f} vs {lm:.2f} goals). In past seasons the bookmakers were right in cases like this, "
                          f"and teams went even {'further below' if delta > 0 else 'further beyond'} the stats")
    lm_ = d.get("league_model")
    if lm_ and mkt and d["home"].get("fd_name") and d["away"].get("fd_name"):
        xgm = lm_.xg_means(d["home"]["fd_name"], d["away"]["fd_name"])
        if xgm:
            for side, key, xv, lmk in (("home", "goals_h", xgm[0], mkt.lam_h), ("away", "goals_a", xgm[1], mkt.lam_a)):
                delta = math.log(xv / lmk)
                adj[key] = _clip(adj.get(key, 0) + COEF["xg_gap"] * delta)
                signals.append(delta)
                if abs(delta) > 0.15:
                    ev.append(f"{d[side]['name']}'s chances created (xG) point to {xv:.2f} goals here, "
                              f"vs {lmk:.2f} in the odds")
    for side, key in (("home", "goals_h"), ("away", "goals_a")):
        f = form.get(side)
        if f and f["n"] >= 3 and mkt:
            exp_for = mkt.lam_h if side == "home" else mkt.lam_a
            delta = math.log((f["gf"] / f["n"] + 0.5) / (exp_for + 0.5))
            adj[key] = _clip(adj.get(key, 0) + COEF["form_gap"] * delta)
            signals.append(delta)
            ev.append(f"{d[side]['name']} last {f['n']}: {f['record']} "
                      f"({f['gf']} scored, {f['ga']} conceded)")
    cov = 0.6 * cov_hist + 0.4 * (1 if form.get("home") and form.get("away") else 0.3)
    score = 100 * (0.7 * cov + 0.3 * _agreement(signals))
    return ParamResult("performance", score, cov, adj, ev)


# ----------------------------------------------------------------- 3. Squad
def squad(d: dict) -> ParamResult:
    """Absences weighted by how much of the team's goal threat each player
    carries (from the Machine's own player memory), plus the predicted XI."""
    ev, adj = [], {}
    inj = d.get("injuries")
    lu = d.get("lineup") or {}
    if inj is None and not lu:
        return ParamResult("squad", 15.0, 0.1, {}, ["No squad data available"])
    known_sides = 0
    for side, att in (("home", "goals_h"), ("away", "goals_a")):
        team = d[side]["name"]
        L = lu.get(side) or {}
        out = [p for p in (inj or {}).get(side, []) if p["type"] == "Missing Fixture"]
        doubt = [p for p in (inj or {}).get(side, []) if p["type"] != "Missing Fixture"]
        if L.get("known"):
            known_sides += 1
            lost = L.get("importance_out", 0.0)
            if lost > 0.04:
                # replacements already credited, and the market prices most
                # known absences: untested, so deliberately small
                adj[att] = adj.get(att, 0) - min(0.35 * lost, 0.08)
            key_out = sorted(L.get("out", []), key=lambda p: -p["share90"])
            if key_out:
                names = ", ".join(f"{p['name']} ({p['share90']:.0%} of the attack)" for p in key_out[:3])
                ev.append(f"{team} without {names}")
            if L.get("in"):
                ev.append(f"{team} likely to bring in " + ", ".join(p["name"] for p in L["in"][:3]))
            if not key_out and not doubt:
                ev.append(f"{team}: no regular starter ruled out")
        elif out:
            # no player memory yet: fall back to a count above the usual
            hit = min(max(0.5 * len(out) + 0.25 * len(doubt) - 1.5, 0), 4.0)
            if hit:
                adj[att] = adj.get(att, 0) - 0.02 * hit
            ev.append(f"{team}: {len(out)} ruled out ({', '.join(p['name'] for p in out[:4])})")
        if doubt:
            ev.append(f"{team} doubts: " + ", ".join(p["name"] for p in doubt[:3]))
    cov = 0.45 + 0.2 * known_sides + (0.1 if inj is not None else 0)
    return ParamResult("squad", 100 * min(cov, 0.95), min(cov, 0.95), {k: _clip(v) for k, v in adj.items()}, ev)


# -------------------------------------------------------------- 4. Tactical
def tactical(d: dict) -> ParamResult:
    """Style proxies from the stat models: chance creation vs finishing,
    and how each side's style feeds corners and fouls."""
    ev, adj = [], {}
    lm = d.get("league_model")
    h, a = d["home"].get("fd_name"), d["away"].get("fd_name")
    sm = d.get("side_models") or {}
    if not lm and sm:
        return _tactical_cross(d, sm)
    if not lm or not h or not a or "sot" not in lm.stats:
        return ParamResult("tactical", 20.0, 0.15, {}, ["Not enough style data for this matchup"])
    g, s = lm.stats["goals"], lm.stats["sot"]
    for side, team, key in (("home", h, "goals_h"), ("away", a, "goals_a")):
        ig, isot = g.idx(team), s.idx(team)
        if ig is None or isot is None:
            continue
        # Calibrated: sides creating more on-target shots than their goals
        # suggest score LESS than the market expects (the market over-reads
        # shot volume), and clinical sides keep scoring.
        gap = s.att[isot] - g.att[ig]
        adj[key] = _clip(COEF["finishing_gap"] * gap, -0.05, 0.05)
        if abs(gap) > 0.12:
            ev.append(f"{d[side]['name']} {'create lots of shots but score fewer goals' if gap > 0 else 'score more goals than their shots suggest'}"
                      f". In past seasons teams like this {'kept underperforming' if gap > 0 else 'kept it up'} against the odds")
    for stat in ("corners", "fouls"):
        m = lm.stats.get(stat)
        if m and m.idx(h) is not None and m.idx(a) is not None:
            mh, ma = m.means(h, a, stat)
            lg_avg = math.exp(m.base) * 2
            if (mh + ma) / lg_avg > 1.15:
                ev.append(f"Styles point to a high {stat} count ({mh + ma:.1f} expected)")
            elif (mh + ma) / lg_avg < 0.87:
                ev.append(f"Styles point to a low {stat} count ({mh + ma:.1f} expected)")
    cov = 0.6  # formations and pressing data are not in the free tier
    score = 100 * (0.8 * cov + 0.2 * 0.5)
    return ParamResult("tactical", score, cov, adj, ev)


def _tactical_cross(d: dict, sm: dict) -> ParamResult:
    """Teams from different leagues: read each side's style from its own
    domestic model (relative to its league, so it travels)."""
    ev, adj, known = [], {}, 0
    for side, key in (("home", "goals_h"), ("away", "goals_a")):
        m, team = sm.get(side), d[side].get("fd_name")
        if not m or "sot" not in m.stats:
            continue
        g, s = m.stats["goals"], m.stats["sot"]
        ig, isot = g.idx(team), s.idx(team)
        if ig is None or isot is None:
            continue
        known += 1
        gap = s.att[isot] - g.att[ig]
        adj[key] = _clip(COEF["finishing_gap"] * gap, -0.05, 0.05)
        if abs(gap) > 0.12:
            ev.append(f"{d[side]['name']} {'create lots of shots but score fewer goals' if gap > 0 else 'score more goals than their shots suggest'}"
                      f" in their own league")
        for stat in ("corners", "fouls"):
            sm_ = m.stats.get(stat)
            if sm_ and sm_.idx(team) is not None:
                lvl = sm_.att[sm_.idx(team)]
                if abs(lvl) > 0.15:
                    ev.append(f"{d[side]['name']} {'win' if stat == 'corners' else 'commit'} "
                              f"{'many more' if lvl > 0 else 'far fewer'} {stat} than their league's average")
    if not known:
        return ParamResult("tactical", 20.0, 0.15, {}, ["Not enough style data for this matchup"])
    cov = 0.3 * known
    return ParamResult("tactical", 100 * (0.8 * cov + 0.2 * 0.5), cov, adj, ev)


# -------------------------------------------------------------- 5. External
def external(d: dict) -> ParamResult:
    ev, adj, parts = [], {}, 0
    w = d.get("weather")
    if w:
        parts += 1
        if w["rain_mm"] >= 2:
            adj["goals_h"] = adj.get("goals_h", 0) - 0.03
            adj["goals_a"] = adj.get("goals_a", 0) - 0.03
            ev.append(f"Heavy rain forecast ({w['rain_mm']:.1f} mm/h)")
        if w["wind_kmh"] >= 35:
            adj["goals_h"] = adj.get("goals_h", 0) - 0.03
            adj["goals_a"] = adj.get("goals_a", 0) - 0.03
            ev.append(f"Strong wind ({w['wind_kmh']:.0f} km/h)")
        if not ev:
            ev.append(f"Weather is no factor ({w['temp_c']:.0f}°C, {w['wind_kmh']:.0f} km/h wind)")
    rest = d.get("rest_days")
    if rest:
        parts += 1
        for side, att, opp in (("home", "goals_h", "goals_a"), ("away", "goals_a", "goals_h")):
            other = "away" if side == "home" else "home"
            if rest.get(side) is not None and rest.get(other) is not None:
                if rest[side] <= 3 and rest[other] >= 5:
                    adj[att] = adj.get(att, 0) - 0.04
                    adj[opp] = adj.get(opp, 0) + 0.03
                    ev.append(f"{d[side]['name']} on {rest[side]} days' rest vs {rest[other]} for the opponent")
    ref = d.get("referee")
    if ref and ref.get("cards_ratio"):
        parts += 1
        adj["yellows"] = _clip(math.log(ref["cards_ratio"]) * 0.6, -0.2, 0.2)
        if abs(ref["cards_ratio"] - 1) > 0.12:
            ev.append(f"Referee {ref['name']} shows {'more' if ref['cards_ratio'] > 1 else 'fewer'} cards than average "
                      f"({ref['cards_ratio']:.2f}x over {ref['games']} games)")
    if d.get("manager_change"):
        ev.append(d["manager_change"])
    cov = parts / 3
    score = 100 * (0.8 * cov + 0.2)
    return ParamResult("external", score, cov, {k: _clip(v, -0.2, 0.2) for k, v in adj.items()}, ev)


# ---------------------------------------------------- 6. Statistical & Market
def market(d: dict) -> ParamResult:
    q = d.get("quotes") or {}
    if not q:
        return ParamResult("market", 10.0, 0.0, {}, ["No odds available: the Machine cannot anchor to a market"])
    n_markets = len(q)
    books = np.median([v["books"] for v in q.values()])
    err = d.get("anchor_error", 1.0)
    fit = 1.0 if err != err else max(0.0, 1 - err * 20)  # nan -> treat as fine
    cov = min(1, n_markets / 40) * 0.5 + min(1, books / 8) * 0.3 + fit * 0.2
    ev = [f"{n_markets} selections priced by up to {int(books)} bookmakers"]
    mk = d.get("anchored")
    if mk:
        ev.append(f"Market expects {mk.lam_h:.2f} - {mk.lam_a:.2f} goals")
    return ParamResult("market", 100 * cov, cov, {}, ev)


ALL = {"context": context, "performance": performance, "squad": squad,
       "tactical": tactical, "external": external, "market": market}


def research_score(results: dict, weights: dict) -> float:
    """S = sum_i W_i * R_i"""
    return float(sum(weights[k] * results[k].score for k in weights))


def combine(results: dict) -> tuple[dict, dict]:
    """Add the parameters' adjustments together. A signal that at least one
    other parameter backs (same direction, same quantity) keeps full
    weight; a lone signal is halved. Returns (total adj, contributions)."""
    keys = {k for r in results.values() for k in r.adj}
    total, contrib = {}, {}
    for key in keys:
        vals = {n: r.adj.get(key, 0.0) for n, r in results.items() if abs(r.adj.get(key, 0.0)) > 1e-4}
        for n, v in vals.items():
            backed = any(np.sign(v2) == np.sign(v) for n2, v2 in vals.items() if n2 != n)
            eff = v if backed else v * 0.5
            contrib.setdefault(n, {})[key] = eff
            total[key] = total.get(key, 0.0) + eff
    return total, contrib
