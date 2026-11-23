"""Backtest match-story picking against a past season.

For every match: anchor to the bookmakers' closing 1X2 and over/under 2.5,
apply the history-tested signals, run the challenge scenarios, pick, and
settle with the real result. Compares three ways of choosing:
  story    most likely outcome that survives every challenge (new)
  market   most likely outcome by the bookmakers alone (no research)
  value    the old 'biggest disagreement' picking
Prices for profit: real closing odds for 1X2 and over/under 2.5; other
markets at the market-anchored fair price with a typical margin (5% main
markets, 8% others).
    python -m machine.backtest_story 2526
"""
from __future__ import annotations

import json
import re
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from .calibrate import rows_for_season
from .history import LEAGUES, load
from .parameters import COEF
from .simulate import MatchExpectation, simulate
from .story import probs, story_pick

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "backtest"
FT_HT = {"hg", "ag", "tg", "hg1", "ag1", "tg1", "hg2", "ag2", "tg2"}
MAIN = {"1X2", "Double Chance", "Over/Under", "GG/NG", "Draw No Bet"}
CAT = [e for e in json.loads((ROOT / "machine/catalog/markets.json").read_text())
       if e.get("licence") == "licensed" and e.get("group") == "goals"
       and set(re.findall(r"[a-z_][a-z_0-9]*", e["rule"]["win"] + e["rule"].get("push", ""))) <= FT_HT]
N = 5000
import os
FLOOR = float(os.environ.get("STORY_FLOOR", "1.40"))
ONLY_STORY = os.environ.get("ONLY_STORY") == "1"


def demargin(*o):
    inv = np.array([1 / x for x in o]); return inv / inv.sum()


def actual(r):
    F = {"hg": r.hg, "ag": r.ag, "hg1": r.hg1, "ag1": r.ag1}
    F.update(tg=r.hg + r.ag, tg1=r.hg1 + r.ag1, hg2=r.hg - r.hg1, ag2=r.ag - r.ag1)
    F["tg2"] = F["hg2"] + F["ag2"]
    return {k: np.array([v]) for k, v in F.items()}


def settle1(F, e):
    env = {"__builtins__": {}}
    if "push" in e["rule"] and bool(eval(e["rule"]["push"], env, F)[0]):
        return "push"
    return "win" if bool(eval(e["rule"]["win"], env, F)[0]) else "lose"


def price(e, p_mkt_sim, r):
    real = {"1x2-home": r.c_h, "1x2-draw": r.c_d, "1x2-away": r.c_a,
            "over-under-over-2-5": r.c_o25, "over-under-under-2-5": r.c_u25}
    if e["id"] in real and real[e["id"]] == real[e["id"]]:
        return float(real[e["id"]])
    m = 0.05 if e["market"] in MAIN else 0.08
    return 1 / (p_mkt_sim * (1 + m))


def one(r):
    byid = {e["id"]: e for e in CAT}
    signals = {"performance": ("perf_gap", COEF["perf_gap"]), "tactical": ("finishing_gap", COEF["finishing_gap"]),
               "context": ("late_nothing", COEF["late_nothing"])}
    contrib = {}
    for name, (sig, b) in signals.items():
        c = {"goals_h": b * getattr(r, f"{sig}_h"), "goals_a": b * getattr(r, f"{sig}_a")}
        if any(abs(v) > 1e-4 for v in c.values()):
            contrib[name] = c
    total = {k: sum(c.get(k, 0) for c in contrib.values()) for k in ("goals_h", "goals_a")}
    anchored = MatchExpectation(r.mk_h, r.mk_a, rho=-0.05, goal_1h_share=0.44)
    p1 = demargin(r.c_h, r.c_d, r.c_a); po = demargin(r.c_o25, r.c_u25)
    fair = {"1x2-home": p1[0], "1x2-draw": p1[1], "1x2-away": p1[2],
            "over-under-over-2-5": po[0], "over-under-under-2-5": po[1]}
    seed = abs(hash((r.home, r.away, str(r.date)))) % (2 ** 31)
    F_act = actual(r)
    out = {}
    s = story_pick(anchored, total, contrib, CAT, fair, n=N, seed=seed, min_odds=FLOOR)
    mk = probs(simulate(anchored, N, seed), CAT)
    st = probs(simulate(MatchExpectation(anchored.lam_h * np.exp(total["goals_h"]), anchored.lam_a * np.exp(total["goals_a"]),
                                         rho=-0.05, goal_1h_share=0.44), N, seed), CAT)
    # market-only favourite at the same odds floor
    m_best = max((e for e in CAT if mk[e["id"]][0] > 0 and (1 - mk[e["id"]][1]) / mk[e["id"]][0] >= 1.40),
                 key=lambda e: mk[e["id"]][0], default=None)
    # old value picking
    v_best = max((e for e in CAT if 0.25 <= st[e["id"]][0] <= 0.92 and mk[e["id"]][0] > 0.01
                  and (1 - st[e["id"]][1]) / st[e["id"]][0] >= 1.30),
                 key=lambda e: (st[e["id"]][0] / mk[e["id"]][0] - 1) * np.sqrt(st[e["id"]][0]), default=None)
    picks = [("story", byid.get(s["id"]) if s else None, s["p"] if s else None)]
    if not ONLY_STORY:
        picks += [
                       ("market", m_best, mk[m_best["id"]][0] if m_best else None),
                       ("value", v_best, st[v_best["id"]][0] if v_best else None)]
    for name, e, p in picks:
        if e is None:
            continue
        res = settle1(F_act, e)
        odds = price(e, mk[e["id"]][0], r)
        out[name] = {"id": e["id"], "market": e["market"], "p": p, "result": res, "odds": odds,
                     "pnl": 0.0 if res == "push" else (odds - 1 if res == "win" else -1.0)}
    return out


def main(season="2526"):
    df = load()
    res = pd.DataFrame(rows_for_season(df, season)).dropna(subset=["hg1", "ag1", "c_h", "c_o25"])
    from types import SimpleNamespace
    recs = [SimpleNamespace(**d) for d in res.to_dict("records")]
    print("matches:", len(recs), "| markets in play:", len(CAT), flush=True)
    with Pool(2) as pool:
        outs = pool.map(one, recs, chunksize=20)
    summary = {}
    for name in ("story", "market", "value"):
        if not any(name in o for o in outs):
            continue
        x = pd.DataFrame([o[name] for o in outs if name in o])
        d = x[x.result != "push"]
        summary[name] = {"picks": int(len(x)), "won": int((d.result == "win").sum()),
                         "hit_rate": round(float((d.result == "win").mean()), 3),
                         "expected_hit": round(float(d.p.mean()), 3),
                         "avg_odds": round(float(d.odds.mean()), 2),
                         "roi": round(float(x.pnl.sum() / len(x)), 4),
                         "top_markets": x.market.value_counts().head(8).to_dict(),
                         "distinct_markets": int(x.market.nunique())}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"story_{season}_floor{FLOOR:.2f}.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2526")
