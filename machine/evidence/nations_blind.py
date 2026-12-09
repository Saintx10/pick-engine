"""Blind test of the national-team brain (9 Dec 2026): taught on internationals before July 2024, asked about
every international from July 2024 to November 2026 that it had never seen.

    python -m machine.evidence.nations_blind
"""
from __future__ import annotations

import json
import time

import numpy as np
import torch

from ..blackbox import context as CX
from ..blackbox import feed as FD
from ..blackbox import live2 as L2
from ..blackbox import nations as N
from ..blackbox import train2 as TR
from ..blackbox.live import MARGIN_FAIR
from .socratic_score import catalog

CUT = np.datetime64("2024-07-01")


def data():
    f = N.frame()
    D = FD.build(f)
    K = CX.build(D["frame"], D["step"], None)
    D.update(ctx=K["now"], fixture=K["fixture"])
    ids = L2.market_ids()
    Y, OK = L2._labels(D["frame"], ids)
    return D, {"Y": Y, "OK": OK}, ids


def main():
    torch.set_num_threads(2)
    t0 = time.time()
    D, L, ids = data()
    print(f"built {len(D['frame'])} matches, {int(L['OK'].any(0).sum())} markets with answers ({time.time() - t0:.0f}s)", flush=True)
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"]
    test = np.where(ok & (when >= CUT))[0]
    pool = np.where(ok & (when < CUT))[0]
    last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
    stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
    tr = np.setdiff1d(pool, stop)
    Ps = []
    for seed in (7, 11):
        m, _ = TR.fit(D, L, tr, stop, epochs=20, seed=seed, log=lambda x: print(x, flush=True))
        Ps.append(TR.predict(m, D, L, test)[0])
    P = np.mean(Ps, 0)
    Y, OK = L["Y"][test].astype(bool), L["OK"][test].astype(bool)
    Ytr, OKtr = L["Y"][tr].astype(bool), L["OK"][tr].astype(bool)
    normal = (Ytr & OKtr).sum(0) / np.maximum(OKtr.sum(0), 1)
    allowed = catalog(ids)
    out = {"test_matches": int(len(test))}
    # calibration: every call it would consider (allowed, answerable, 1.30+ by its own price, more likely than not)
    m = allowed[None, :] & OK & (P >= 0.5) & (P <= MARGIN_FAIR / 1.30)
    said, land = P[m], Y[m]
    bins = []
    for lo, hi in ((0.5, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.731)):
        i = (said >= lo) & (said < hi)
        if i.sum():
            bins.append({"said": round(float(said[i].mean()), 3), "landed": round(float(land[i].mean()), 3), "n": int(i.sum())})
    out["calibration"] = bins
    # the pick on each match: furthest above an ordinary international, as the clubs' rule
    picks = []
    for k in range(len(test)):
        j = np.where(m[k])[0]
        if len(j):
            b = j[np.argmax(P[k, j] - normal[j])]
            picks.append((P[k, b], Y[k, b], MARGIN_FAIR / P[k, b], P[k, b] - normal[b]))
    picks = np.array(picks)
    n = len(picks)
    landed = picks[:, 1].mean()
    out["picks"] = {"n": n, "said": round(float(picks[:, 0].mean()), 3), "landed": round(float(landed), 3),
                    "plus_minus": round(float(1.96 * np.sqrt(landed * (1 - landed) / n)), 3),
                    "avg_price": round(float(picks[:, 2].mean()), 2),
                    "return": round(float(np.mean(picks[:, 1] * picks[:, 2]) - 1), 3)}
    strong = picks[picks[:, 3] >= 0.15]
    if len(strong):
        out["picks_clear_of_ordinary_by_15"] = {"n": len(strong), "said": round(float(strong[:, 0].mean()), 3),
                                                "landed": round(float(strong[:, 1].mean()), 3)}
    print(json.dumps(out, indent=1))
    json.dump(out, open("/tmp/nations_blind.json", "w"), indent=1)


if __name__ == "__main__":
    main()
