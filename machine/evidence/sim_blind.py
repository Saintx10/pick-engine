"""Blind test of the new Machine (10 Dec 2026): read, simulate, pattern, cross-check, pick (machine/sim) against
the rule in force (R20: the call most likely to win) and the old one (R14), on the same unseen matches.

Brain v2 retaught before each season (socratic_blind.py with the corners and cards kept), its four readings of
each test match simulated at three tempos, 2,500 times each (30,000 a match), every market settled.

    python -m machine.evidence.sim_blind /tmp/sim_fold0.pkl,/tmp/sim_fold1.pkl,/tmp/sim_fold2.pkl /tmp/bb_feed_ctx.pkl 6000
"""
from __future__ import annotations

import pickle
import sys
import time

import numpy as np

from .. import labels as LB
from .. import sim as S
from ..blackbox.live import MARGIN_FAIR
from . import winscale_blind as W


def main(paths, feed, sample="6000", save=None):
    folds = [f for p in paths.split(",") for f in pickle.load(open(p, "rb"))["folds"]]
    ids = pickle.load(open(paths.split(",")[0], "rb"))["ids"]
    assert ids == S.market_ids(), "the simulator's market list must be the brain's"
    cat = W.catalog(ids)
    allowed = np.array([LB.allowed(e["market"], e["selection"]) for e in cat])
    D = pickle.load(open(feed, "rb"))
    fr = D["frame"]
    when = fr["date"].to_numpy("datetime64[D]")
    won, push, known = W.outcomes(fr, cat)
    rng = np.random.default_rng(0)
    per = int(sample) // len(folds)
    res = {"sim": [], "R20": [], "R14": []}
    stories, kept = [], []
    t0 = time.time()
    for f in folds:
        start = np.datetime64(f["from"])
        before = np.where(D["scored"] & (when < start))[0]
        kb = known[before]
        pb = (push[before] & kb).sum(0) / np.maximum(kb.sum(0), 1)
        t = f["test"]
        Pc, G = f["full"][0].astype(np.float32), f["full"][1]
        pp = W.grid_push(cat, G)
        pp = np.where(np.isnan(pp), pb[None, :], pp)
        Pw, nw = Pc * (1 - pp), f["normal"] * (1 - pb)
        price_brain = MARGIN_FAIR / np.maximum(Pc, 1e-6)
        days = np.unique(when[t])
        rng.shuffle(days)
        pick_k, total = [], 0
        for d in days:                                 # whole days, so the day's products can be judged too
            ks = np.where(when[t] == d)[0]
            pick_k += list(ks)
            total += len(ks)
            if total >= per:
                break
        for k in pick_k:
            i = t[k]
            if not known[i].any():
                continue
            reads = {h: (f[h][1][k].astype(np.float32), f[h][2][k]) for h in ("full", "no_meetings", "no_file", "last5")}
            sims = S.simulate(reads, n=2500, seed=int(i))
            p = S.decide(sims, allowed & known[i], ids=ids)
            if p is None:
                continue
            j = ids.index(p["id"])
            res["sim"].append((won[i, j], push[i, j], p["price"]))
            kept.append({"date": str(when[i]), "match": int(i), "won": bool(won[i, j]), "push": bool(push[i, j]),
                         "price": p["price"], "_worst": p["_worst"], "id": p["id"], "story": p["story_id"]})
            stories.append(p["story_id"])
            ok = allowed & known[i] & (price_brain[k] >= 1.30) & (Pw[k] >= 0.5)
            jj = np.where(ok)[0]
            if len(jj):
                b = jj[np.argmax(Pw[k, jj])]
                res["R20"].append((won[i, b], push[i, b], price_brain[k, b]))
                b = jj[np.argmax(Pw[k, jj] - nw[jj])]
                res["R14"].append((won[i, b], push[i, b], price_brain[k, b]))
        print(f"fold {f['from']} done, {len(res['sim'])} picks so far ({time.time() - t0:.0f}s)", flush=True)
    for name, r in res.items():
        a = np.array(r, float)
        w, q, pr = a[:, 0], a[:, 1], a[:, 2]
        n = len(a)
        print(f"{name:4s} {n:5d} picks | won {w.mean():.3f} (+/-{1.96 * np.sqrt(w.mean() * (1 - w.mean()) / n):.3f}) "
              f"refunded {q.mean():.3f} lost {1 - w.mean() - q.mean():.3f} | price {pr.mean():.2f} | return {np.mean(w * pr + q) - 1:+.3f}")
    if save:
        pickle.dump(kept, open(save, "wb"))
    print("stories picked:", np.bincount(stories, minlength=S.N_STORIES).tolist())


if __name__ == "__main__":
    main(*sys.argv[1:5])
