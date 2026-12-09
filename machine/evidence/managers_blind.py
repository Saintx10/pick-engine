"""Blind test (9 Dec 2026): does filling in the managers since July (context.fill_recent) help?

Brain v2 is taught on matches before July 2026 only, then asked about Jul-Dec 2026 twice: with the
manager gap as it was, and with it filled. Same brain, same matches; only the file differs.

    python -m machine.evidence.managers_blind /tmp/bb_feed_ctx.pkl /tmp/bb_labels.npz
"""
from __future__ import annotations

import pickle
import sys

import numpy as np
import torch

from ..blackbox import context as CX
from ..blackbox import train2 as TR
from .socratic_score import catalog
from ..blackbox.live import MARGIN_FAIR


def main(feed, labels):
    torch.set_num_threads(2)
    D = pickle.load(open(feed, "rb"))
    z = np.load(labels, allow_pickle=True)
    L = {"Y": z["Y"], "OK": z["OK"]}
    fr = D["frame"]
    mgr = CX.managers.__wrapped__(fr) if hasattr(CX.managers, "__wrapped__") else CX.managers(fr)
    filled = CX.fill_recent(fr, mgr)
    when = fr["date"].to_numpy("datetime64[D]")
    cut = np.datetime64(CX.HISTORY_END)
    ok = D["scored"] & (when >= np.datetime64("2002-01-01"))
    test = np.where(ok & (when > cut))[0]
    changed = (filled["mgr_h"].notna() | filled["mgr_a"].notna()).to_numpy()[test]
    print(f"test matches {len(test)}, with a manager filled {changed.sum()}", flush=True)
    K0 = CX.build(fr, D["step"], mgr)
    K1 = CX.build(fr, D["step"], filled)
    pool = np.where(ok & (when < cut))[0]
    last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
    stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
    tr = np.setdiff1d(pool, stop)
    res = {}
    for seed in (7, 11):
        D.update(ctx=K0["now"], fixture=K0["fixture"])
        model, _ = TR.fit(D, L, tr, stop, epochs=12, seed=seed, log=lambda x: print(x, flush=True))
        for name, K in (("gap", K0), ("filled", K1)):
            D.update(ctx=K["now"], fixture=K["fixture"])
            res.setdefault(name, []).append(TR.predict(model, D, L, test)[0])
    pickle.dump({"test": test, "changed": changed, **{k: np.mean(v, 0) for k, v in res.items()}}, open("/tmp/mgr_blind.pkl", "wb"))
    Y, OK = L["Y"][test].astype(bool), L["OK"][test].astype(bool)
    allowed = catalog(list(z["ids"]))
    for sub, rows in (("all", np.ones(len(test), bool)), ("filled matches", changed)):
        for name in ("gap", "filled"):
            P = np.clip(np.mean(res[name], 0)[rows], 1e-6, 1 - 1e-6)
            y, o = Y[rows], OK[rows]
            ll = -np.mean((y * np.log(P) + (~y) * np.log(1 - P))[o])
            # the pick on each match: furthest above ordinary among p>=0.5 at its own 1.30+ (ordinary: training base rate)
            print(f"{sub:15s} {name:7s} market loss {ll:.5f}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
