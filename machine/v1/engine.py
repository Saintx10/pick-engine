"""The V1 engine: from what the models learned to the day's calls.

For one match:
 1. See it: the match row (team picture, calendar, the XI and who is
    missing from it, early odds), exactly as the models saw history.
 2. Imagine it: the five ensemble models each give the chance of every
    exact scoreline, plus corners and cards; the scorer model gives each
    starter's chance to score. 100,000 futures are drawn from the averaged
    learned distribution: every goal with a minute and a scorer, corners and
    cards per half. Every one of the 800+ active markets is settled on them.
 3. Remember: each market's chance is corrected by pick memory, i.e. how
    calls of that kind, in that kind of match, actually landed (blind
    replays of history plus the Machine's own graded calls).
 4. Doubt it (the learned adversary). Nothing is assumed: the adversary
    only tests what is genuinely uncertain at decision time, and lets the
    learned models say what it would change:
      - each of the five ensemble minds on its own (where they disagree, the
        Machine does not know)
      - if the XI is not confirmed: one more regular missing; the in-form
        scorer missing. The models learned from 150,000 real team-games what
        absences did, and sometimes a side plays better without him.
    A market's worst case is the lowest chance it gets in any of them.
 5. Stay silent when the signal is weak: a call is made only if its worst
    case clears the bar (higher for market kinds with no memory yet) and a
    bookmaker would plausibly pay at least 1.30. Otherwise: Irrelevant.
 6. The one future: the correct score whose worst case is highest among
    those that agree with the call, and its goals named from the futures
    that ended that way (a name only when the scorer model is serious).
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from ..brain import ratings as RT
from ..brain.memory import calibrate
from ..funnel import price
from ..simulate import DEFAULT_STATS, MatchExpectation, simulate
from . import features as FE
from . import score as SC
from . import scorer as SCO

ROOT = Path(__file__).resolve().parents[2]
N_STORY, N_DOUBT = 100_000, 20_000
MIN_ODDS = 1.30
BAR_ABOVE = 0.015      # how far above an ordinary match's best call a call must be


def bar() -> float:
    """Stay silent when the signal is weak. In 25,000 blind matches, the best
    call an ordinary match offers at 1.30 or more lands about 72-73% of the
    time. The Machine speaks only when a match offers clearly more than that,
    in its worst case."""
    try:
        doc = json.loads((ROOT / "data" / "v1" / "memory.json").read_text())
        b = doc.get("best_call") or {}
        n = sum(v[0] for v in b.values())
        base = sum(v[1] for v in b.values()) / n if n else 0.725
    except Exception:
        base = 0.725
    return round(base + BAR_ABOVE, 3)


BAR = bar()
# a market no bookmaker showed us is priced from its own chance (fair odds x 0.95),
# so at 1.30+ its chance is at most ~73%: for those, the signal is that every
# doubting mind still keeps it at 70% or more
BAR_UNPRICED = 0.71
SLIP_BAND = (1.45, 2.30)   # legs for Finch and The Number also come from here
SLIP_SHORT = 12
UNPROVEN = 0.02        # a market kind with no memory must clear a higher bar
MARGIN = 0.95          # a bookmaker's price for a market it does not show us: fair odds x 0.95
SHORTLIST = 25
NAME_P = 0.30          # the scorer model must give a named scorer at least this chance


# ------------------------------------------------------------------ seeing
def _team_calendar(team_id, kickoff: pd.Timestamp):
    idx = ROOT / "data" / "players" / "team_matches.json"
    if not idx.exists():
        return None, None
    dates = []
    for x in json.loads(idx.read_text()).get(str(team_id), []):
        d = pd.Timestamp(x["date"][:10]) if isinstance(x, dict) and x.get("date") else None
        if d is not None and d < kickoff.normalize():
            dates.append(d)
    if not dates:
        return None, None
    dates = sorted(set(dates))
    return sum(1 for d in dates if 0 < (kickoff.normalize() - d).days <= 14), min((kickoff.normalize() - dates[-1]).days, 21)


def xi_features(d: dict, side: str) -> dict:
    """Who is missing from the usual XI (predicted or confirmed XI vs the last 5 games)."""
    from .. import players as PL
    tid = d[side].get("id")
    out = {c: np.nan for c in FE.TEAM_COLS}
    ko = pd.Timestamp(d["kickoff"][:10])
    g14, rest = _team_calendar(tid, ko)
    out["games14"], out["rest_all"] = g14 if g14 is not None else np.nan, rest if rest is not None else np.nan
    L = (d.get("lineup") or {}).get(side) or {}
    ms = PL.team_matches(tid)[:5] if tid else []
    if not L.get("known") or len(ms) < 3:
        return out
    xi = {str(p.get("id")) for p in L.get("xi") or []}
    starts, goals = {}, {}
    for rows in ms:
        for r in rows:
            if r["starter"]:
                starts[str(r["id"])] = starts.get(str(r["id"]), 0) + 1
            goals[str(r["id"])] = goals.get(str(r["id"]), 0) + r["goals"]
    usual = {p for p, k in starts.items() if k >= 3}
    top = max(goals.items(), key=lambda kv: kv[1]) if goals else (None, 0)
    out.update(usual_missing=len(usual - xi), usual_size=len(usual),
               top_scorer_missing=int(top[1] >= 2 and top[0] not in xi))
    return out


def match_row(d: dict, R, art: dict) -> pd.DataFrame:
    code, h, a = d.get("league_code"), d["home"].get("fd_name"), d["away"].get("fd_name")
    day = pd.Timestamp(d["kickoff"][:10])
    lg = code if (code and R is not None and code in R.mu["goals"]) else "__none__"
    hh, aa = h or f"?{d['home']['name']}", a or f"?{d['away']['name']}"
    season = (R.cur_season.get(lg) if R is not None else None) or 0
    f = R.features(hh, aa, lg, season, day) if R is not None else {}
    q = d.get("quotes") or {}
    nv = lambda k: (q.get(k) or {}).get("novig")
    odds = {"odds_h": nv("1x2-home"), "odds_d": nv("1x2-draw"), "odds_a": nv("1x2-away"),
            "odds_o25": nv("over-under-over-2-5")}
    row = {**f, **odds}
    for side, s in (("home", "h"), ("away", "a")):
        for k, v in xi_features(d, side).items():
            row[f"{k}_{s}"] = v
    X = pd.DataFrame([row])
    X["tier"] = RT.TIER.get(code, 1)
    X["elo_gap"] = X.get("elo_h", np.nan) - X.get("elo_a", np.nan)
    for c in art["columns"]:
        if c not in X:
            X[c] = np.nan
    return X[art["columns"]].apply(pd.to_numeric, errors="coerce").astype(float)


def scenarios(X: pd.DataFrame, d: dict) -> dict[str, pd.DataFrame]:
    """Only what is still unknown when the Machine decides."""
    out = {"as seen": X}
    for side, s in (("home", "h"), ("away", "a")):
        L = (d.get("lineup") or {}).get(side) or {}
        if L.get("confirmed"):
            continue
        if np.isfinite(X[f"usual_missing_{s}"].iloc[0]):
            v = X.copy(); v[f"usual_missing_{s}"] += 1; out[f"{side}: one more regular missing"] = v
        if X[f"top_scorer_missing_{s}"].iloc[0] == 0:
            v = X.copy(); v[f"top_scorer_missing_{s}"] = 1; out[f"{side}: in-form scorer missing"] = v
    return out


# --------------------------------------------------------------- imagining
def players_for(d: dict, xg_h: float, xg_a: float) -> tuple[dict, dict]:
    """Starters' chances from the scorer model -> shares of their team's goals."""
    from .. import players as PL
    shares, chance = {}, {}
    for side, xg, home in (("home", xg_h, True), ("away", xg_a, False)):
        L = (d.get("lineup") or {}).get(side) or {}
        if not L.get("known"):
            continue
        ch = SCO.chances(PL.team_matches(d[side]["id"]), L.get("xi") or [], xg, home)
        lst, tot = [], 0.0
        for name, p in ch:
            e = -math.log(max(1 - p, 1e-6))          # his expected goals, given his chance to score at least one
            lst.append((name, e / max(xg, 0.05)))
            tot += e / max(xg, 0.05)
        if tot > 0.92:                                # the rest belongs to substitutes and own goals
            lst = [(n, s * 0.92 / tot) for n, s in lst]
        shares[side] = lst
        chance.update({n: p for n, p in ch})
    return shares, chance


def expectation(p: dict, i: int, art: dict, league: str | None, players: dict) -> MatchExpectation:
    c = art["constants"]
    S = p["score"][i]
    disp = art.get("dispersion") or {}
    k_c = float(np.mean([disp.get("corners_h", 14), disp.get("corners_a", 14)]))
    st = {"corners": (float(p["corners_h"][i]), float(p["corners_a"][i]), k_c, DEFAULT_STATS["corners"][3]),
          "yellows": (max(float(p["cards_h"][i]) - 0.10, 0.2), max(float(p["cards_a"][i]) - 0.115, 0.2),
                      DEFAULT_STATS["yellows"][2], DEFAULT_STATS["yellows"][3])}
    xh, xa = SCO.team_xg(S[None, :], "h")[0], SCO.team_xg(S[None, :], "a")[0]
    return MatchExpectation(float(xh), float(xa), goal_1h_share=c["goal_1h"].get(league or "", 0.445), stats=st,
                            players=players, score_probs=S, tail=c["tail"], minute_hist=c["minutes"])


def _predict_all(art, Xs: dict) -> dict:
    """{scenario: [prediction per ensemble mind]}"""
    return {name: [SC.predict(m, X) for m in art["ensemble"]] for name, X in Xs.items()}


def _mean(preds: list[dict]) -> dict:
    return {k: np.mean([p[k] for p in preds], axis=0) for k in preds[0]}


# ------------------------------------------------------------------ deciding
def family(market: str) -> str:
    return re.sub(r"\s*[-(].*$", "", market).strip() if not market.startswith(("1st Half", "2nd Half")) \
        else " ".join(market.split()[:2])


def analyse(d: dict, entries: list[dict], by_id: dict, art: dict, R, cal: dict | None, force: tuple = ()) -> dict:
    X = match_row(d, R, art)
    Xs = scenarios(X, d)
    P = _predict_all(art, Xs)
    story = _mean(P["as seen"])
    xh, xa = SCO.team_xg(story["score"], "h")[0], SCO.team_xg(story["score"], "a")[0]
    players, chance = players_for(d, xh, xa)
    lg = d.get("league_code")
    F = simulate(expectation(story, 0, art, lg, players), n=N_STORY, seed=11)
    lam = (xh, xa)
    raw = price(F, entries)
    quotes = d.get("quotes") or {}
    base, known = {}, {}
    for key, p in raw.items():
        base[key], known[key] = calibrate(p, by_id[key.partition("@")[0]]["market"], lam, cal)
    cands = []
    for key, p in base.items():
        bid, _, who = key.partition("@")
        q = quotes.get(bid) if not who else None
        odds = (q or {}).get("median")
        est = odds if odds else (MARGIN / p if p > 0 else None)
        if not est or est < MIN_ODDS or p < 0.40:
            continue
        cands.append((p, key, odds, est))
    cands.sort(reverse=True)
    sure = [c for c in cands if c[0] >= min(BAR, BAR_UNPRICED) - 0.05][:SHORTLIST]
    # the slips need longer prices: the strongest calls between 1.45 and 2.30, doubted the same way
    longer = [c for c in cands if SLIP_BAND[0] <= c[3] <= SLIP_BAND[1]][:SLIP_SHORT]
    short = [(p_, k, o) for p_, k, o, _ in {c[1]: c for c in sure + longer}.values()]
    for k in force:   # a published call being re-checked is always re-tested
        if k in base and all(k != s[1] for s in short):
            short.append((base[k], k, (quotes.get(k) or {}).get("median")))
    need = list({by_id[k.partition("@")[0]]["id"]: by_id[k.partition("@")[0]] for _, k, _ in short}.values())
    worst = {k: base[k] for _, k, _ in short}
    why = {k: "story" for _, k, _ in short}
    doubt_scores = [story["score"][0]]
    seed = 23
    for name, preds in P.items():
        for i, pr in enumerate(preds):
            doubt_scores.append(pr["score"][0])
            if not short:
                continue
            seed += 1
            Fk = simulate(expectation(pr, 0, art, lg, players), n=N_DOUBT, seed=seed)
            Pk = price(Fk, need)
            for _, k, _ in short:
                v = calibrate(Pk.get(k, 0.0), by_id[k.partition("@")[0]]["market"], lam, cal)[0]
                if v < worst[k]:
                    worst[k], why[k] = v, f"{name}, mind {i + 1}"
    rows = []
    for p, key, odds in short:
        bid, _, who = key.partition("@")
        e = by_id[bid]
        bar = (BAR if odds else BAR_UNPRICED) + (0.0 if known[key] else UNPROVEN)
        sel = e["selection"]
        if who:
            sel = who if e["market"] != "Player Goals" else f"{who} {sel.split()[-1]}"
        est = odds if odds else MARGIN / base[key]
        rows.append({"id": key, "market": e["market"], "selection": sel, "tier": e["tier"],
                     "p_said": round(raw[key], 4), "p_base": round(base[key], 4), "p_worst": round(worst[key], 4),
                     "memory": known[key], "bar": round(bar, 3), "room": round(worst[key] - bar, 4),
                     "odds_seen": odds, "priced": bool(odds), "branch": why[key],
                     "p_novig": None if who else (quotes.get(bid) or {}).get("novig"),
                     "min_odds": round(max(MIN_ODDS, est), 2)})
    rows.sort(key=lambda r: -r["room"])
    survivors = [r for r in rows if r["room"] >= 0]
    legs = sorted([r for r in rows if r["room"] < 0 and r["p_worst"] >= 0.55], key=lambda r: -r["p_worst"])
    # the night's slate: every market it took seriously, graded after the match (the feedback loop)
    slate = [{"id": k, "market": by_id[k.partition("@")[0]]["market"], "selection": by_id[k.partition("@")[0]]["selection"] + (f" ({k.partition('@')[2]})" if "@" in k else ""), "p_said": round(raw[k], 4), "p_base": round(v, 4)}
             for k, v in sorted(base.items(), key=lambda kv: -kv[1]) if 0.5 <= v <= 0.9][:80]
    return {"classification": "RELEVANT" if survivors else "IRRELEVANT", "pick": survivors[0] if survivors else None,
            "base": base, "worst": worst, "slate": slate, "forced_base": {k: base.get(k) for k in force},
            "survivors": survivors, "legs": legs, "contender": rows[0] if rows else None, "F": F, "lam": lam,
            "doubt_scores": doubt_scores, "chance": chance, "considered": len(base), "shortlist": len(short),
            "rows": {r["id"]: r for r in rows}, "x": {"xg": [round(xh, 3), round(xa, 3)],
                                                       "scenarios": list(Xs)}}
