"""Simulate unseen matches once and keep what every pick rule needs (10 Dec 2026), so rules can be compared fast.

For each match (whole days, sampled): per scenario, how many of its simulated matches each market won (12 x M);
summed over scenarios, how many of each story's matches each market won (18 x M) and pushed; the story counts;
and how every market really settled.

    python -m machine.evidence.sim_cache /tmp/sim_fold0.pkl /tmp/bb_feed_ctx.pkl 1500 /tmp/simcache0.pkl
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

N_SIM = 2500


def main(path, feed, sample, out):
    R = pickle.load(open(path, "rb"))
    ids = R["ids"]
    assert ids == S.market_ids()
    cat = W.catalog(ids)
    allowed = np.array([LB.allowed(e["market"], e["selection"]) for e in cat])
    D = pickle.load(open(feed, "rb"))
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    won, push, known = W.outcomes(D["frame"], cat)
    rng = np.random.default_rng(0)
    rows = []
    t0 = time.time()
    for f in R["folds"]:
        start = np.datetime64(f["from"])
        before = np.where(D["scored"] & (when < start))[0]
        kb = known[before]
        pb = (push[before] & kb).sum(0) / np.maximum(kb.sum(0), 1)
        t = f["test"]
        Pc, G = f["full"][0].astype(np.float32), f["full"][1]
        pp = W.grid_push(cat, G)
        pp = np.where(np.isnan(pp), pb[None, :], pp)
        Pw, nw = Pc * (1 - pp), f["normal"] * (1 - pb)
        days = np.unique(when[t])
        rng.shuffle(days)
        ks = []
        for d in days:
            ks += list(np.where(when[t] == d)[0])
            if len(ks) >= int(sample):
                break
        for k in ks:
            i = t[k]
            if not known[i].any():
                continue
            reads = {h: (f[h][1][k].astype(np.float32), f[h][2][k]) for h in ("full", "no_meetings", "no_file", "last5")}
            sims = S.simulate(reads, n=N_SIM, seed=int(i))
            v = list(sims.values())
            rows.append({"i": int(i), "date": str(when[i]), "ok": allowed & known[i], "won": won[i], "push": push[i],
                         "scen": np.stack([x["win"].sum(0) for x in v]).astype(np.int16),
                         "scen_push": np.stack([x["push"].sum(0) for x in v]).astype(np.int16),
                         "sw": sum(x["win"] for x in v).astype(np.int32), "sp": sum(x["push"] for x in v).astype(np.int32),
                         "sn": sum(x["story_n"] for x in v), "scen_sn": np.stack([x["story_n"] for x in v]),
                         "Pw": Pw[k].astype(np.float32), "Pc": Pc[k].astype(np.float32), "nw": nw.astype(np.float32)})
            if len(rows) % 200 == 0:
                print(f"{len(rows)} matches ({time.time() - t0:.0f}s)", flush=True)
    pickle.dump({"ids": ids, "n": N_SIM, "rows": rows}, open(out, "wb"))
    print(f"done: {len(rows)} matches", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
