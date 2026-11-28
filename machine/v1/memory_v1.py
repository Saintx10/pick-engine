"""Pick memory for V1: where the learned models run hot or cold, per market
kind and kind of match.

Seeded blind: 25,000 past matches the score model predicted without seeing
them (walk-forward), each simulated from the learned distribution, every
market the score sheets can settle graded against what happened.

Then the Machine's own record: every call it published, every near-miss
and every market it studied and graded at night (the old Machine's last
days included), worth more than a replayed match each.

Also measured here: how often the single strongest call per match landed at
each level of confidence, so the bar the Machine must clear is set by
evidence, not taste.
"""
from __future__ import annotations

import glob
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ..brain import memory as BM
from ..simulate import DEFAULT_STATS, MatchExpectation, simulate
from . import score as SC
from . import scorer as SCO

ROOT = Path(__file__).resolve().parents[2]
MEM = ROOT / "data" / "v1" / "memory.json"
LIVE_WEIGHT = 5.0
N_SIM = 2000


def _exp(r, art) -> MatchExpectation:
    S = np.array([getattr(r, f"s{k}") for k in range(25)])
    c = art["constants"]
    st = {"corners": (r.corners_h, r.corners_a, 14.0, DEFAULT_STATS["corners"][3]),
          "yellows": (max(r.cards_h - 0.1, 0.2), max(r.cards_a - 0.115, 0.2), 20.0, 0.33)}
    xh, xa = SCO.team_xg(S[None, :], "h")[0], SCO.team_xg(S[None, :], "a")[0]
    return MatchExpectation(float(xh), float(xa), goal_1h_share=c["goal_1h"].get(r.league, 0.445), stats=st,
                            score_probs=S, tail=c["tail"], minute_hist=c["minutes"]), (xh, xa)


def replay(blind: pd.DataFrame, art: dict, sample: int = 25000, seed: int = 5) -> tuple[dict, dict]:
    b = blind.dropna(subset=["hg1", "ag1"])
    if len(b) > sample:
        b = b.sample(sample, random_state=seed)
    mem, best = {}, {}
    env = {"__builtins__": {}}
    for i, r in enumerate(b.itertuples()):
        e, lam = _exp(r, art)
        F = simulate(e, n=N_SIM, seed=i)
        A = BM.actual(r)
        have = set(A)
        ctx = BM.context(*lam)
        top = None
        for g in BM.GRADEABLE:
            if not g["_names"] <= have:
                continue
            win = np.asarray(eval(g["_win"], env, F), bool)
            push = np.asarray(eval(g["_push"], env, F), bool) if g["_push"] else np.zeros(N_SIM, bool)
            den = 1 - push.mean()
            if den <= 0:
                continue
            p = float((win & ~push).mean() / den)
            if p < BM.BINS[0] or p >= BM.BINS[-1] + 0.025:
                continue
            if g["_push"] and bool(eval(g["_push"], env, A)[0]):
                continue
            won = bool(eval(g["_win"], env, A)[0])
            k = f"{BM.BINS[np.searchsorted(BM.BINS, p, side='right') - 1]:.3f}"
            cell = mem.setdefault(BM.family(g["market"]), {}).setdefault(ctx, {}).setdefault(k, [0.0, 0.0, 0.0])
            cell[0] += 1; cell[1] += won; cell[2] += p
            if 0.95 / p >= 1.30 and (top is None or p > top[0]):   # the call it would make at 1.30+
                top = (p, won)
        if top:
            k = f"{math.floor(top[0] * 50) / 50:.2f}"
            c = best.setdefault(k, [0, 0]); c[0] += 1; c[1] += top[1]
        if i % 2500 == 0:
            print(f"memory replay {i}/{len(b)}", flush=True)
    return mem, best


def live_cells() -> dict:
    """Everything the Machine itself said and had graded: published calls,
    near-misses, survivors and the night's graded slate."""
    mem: dict = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "picks" / "20*.json"))):
        doc = json.loads(Path(f).read_text())
        for r in doc["fixtures"]:
            lam = r.get("lam") or [1.3, 1.1]
            seen = set()
            for c in [r.get("pick"), r.get("contender")] + list(r.get("options") or []) + list(r.get("slate") or []):
                if not c or c.get("result") not in ("win", "lose") or c.get("id") in seen:
                    continue
                p = c.get("p_said") or c.get("p_base")
                if p is None or not (BM.BINS[0] <= p < BM.BINS[-1] + 0.025):
                    continue
                seen.add(c["id"])
                k = f"{BM.BINS[max(0, np.searchsorted(BM.BINS, p, side='right') - 1)]:.3f}"
                cell = mem.setdefault(BM.family(c["market"]), {}).setdefault(BM.context(*lam), {}).setdefault(k, [0.0, 0.0, 0.0])
                cell[0] += LIVE_WEIGHT; cell[1] += LIVE_WEIGHT * (c["result"] == "win"); cell[2] += LIVE_WEIGHT * p
    return mem


def save(doc: dict) -> dict:
    live = live_cells()
    doc["model"] = BM.fit(BM.merge(doc["replayed"], live))
    doc["live_graded"] = int(sum(v[0] for ctx in live.values() for bins in ctx.values() for v in bins.values()) / LIVE_WEIGHT)
    MEM.write_text(json.dumps(doc))
    return doc


def build(sample: int = 25000) -> dict:
    blind = pd.read_csv(SC.BLIND, parse_dates=["date"])
    art = SC.load()
    mem, best = replay(blind, art, sample)
    return save({"replayed": mem, "best_call": best})


def refresh() -> dict:
    return save(json.loads(MEM.read_text()))


_MODEL = None


def model() -> dict | None:
    global _MODEL
    if _MODEL is None and MEM.exists():
        _MODEL = json.loads(MEM.read_text()).get("model")
    return _MODEL


if __name__ == "__main__":
    import sys
    (refresh if "refresh" in sys.argv else build)()
