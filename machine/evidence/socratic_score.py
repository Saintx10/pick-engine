"""Score the Socratic blind test: do calls that hold under questioning land more often?

    python -m machine.evidence.socratic_score /tmp/socratic.pkl /tmp/bb_labels.npz
"""
from __future__ import annotations

import pickle
import sys

import numpy as np

from .. import labels as LB
from ..blackbox.live import MARGIN_FAIR

ASKS = ("no_meetings", "no_file", "last5")


def catalog(ids):
    from ..brain import memory as BM
    cat = {e["id"]: e for e in BM.GRADEABLE}
    return np.array([LB.allowed(cat[i]["market"], cat[i]["selection"]) for i in ids])


def calls(fold, Y, OK, allowed, floor=1.30):
    """Every call brain v2 would consider: allowed, more likely than not, its own price at floor or more."""
    P = fold["full"][0].astype(np.float32)
    Q = np.minimum.reduce([fold[a][0].astype(np.float32) for a in ASKS])     # its weakest answer under questioning
    cap = MARGIN_FAIR / floor
    rows = []
    for k in range(len(P)):
        m = allowed & OK[k].astype(bool) & (P[k] >= 0.5) & (P[k] <= cap)
        j = np.where(m)[0]
        if not len(j):
            continue
        rows.append(np.c_[np.full(len(j), k), j, P[k, j], Q[k, j], fold["normal"][j], Y[k, j]])
    return np.concatenate(rows)


def per_day(R, dates, price_min, key):
    """The One: each day, the single call furthest above ordinary (by `key`) with its price at price_min+."""
    price = MARGIN_FAIR / R[:, 2]
    R = R[price >= price_min]
    d = dates[R[:, 0].astype(int)]
    out = []
    for day in np.unique(d):
        S = R[d == day]
        s = key(S)
        if np.isfinite(s).any():
            out.append(S[np.nanargmax(s)])
    return np.array(out)


def main(res_path, labels):
    parts = [pickle.load(open(x, "rb")) for x in res_path.split(",")]
    res = {"ids": parts[0]["ids"], "folds": [f for r in parts for f in r["folds"]]}
    z = np.load(labels, allow_pickle=True)
    allowed = catalog(res["ids"])
    full = lambda S: S[:, 2] - S[:, 4]
    held = lambda S: np.where(S[:, 3] >= 0.5, S[:, 2] - S[:, 4], -np.inf)
    robust = lambda S: S[:, 3] - S[:, 4]
    tot = {"calls": [], "one": {"now": [], "held": [], "robust": []}, "pick": {"now": [], "held": [], "robust": []}}
    for f in res["folds"]:
        Y, OK = z["Y"][f["test"]], z["OK"][f["test"]]
        R = calls(f, Y, OK, allowed)
        tot["calls"].append(R)
        for name, key in (("now", full), ("held", held), ("robust", robust)):
            tot["one"][name].append(per_day(R, f["dates"], 1.50, key))
            # the Machine's pick on each match: the furthest above ordinary on that match
            m = R[:, 0].astype(int)
            s = key(R)
            best = []
            for k in np.unique(m):
                i = np.where(m == k)[0]
                if np.isfinite(s[i]).any():
                    best.append(R[i[np.nanargmax(s[i])]])
            tot["pick"][name].append(np.array(best))
    R = np.concatenate(tot["calls"])
    drop = R[:, 2] - R[:, 3]
    print(f"calls considered: {len(R)}")
    print("by how far the chance fell under questioning (said -> landed):")
    for lo, hi in ((0, .03), (.03, .06), (.06, .10), (.10, .2), (.2, 1)):
        i = (drop >= lo) & (drop < hi)
        if i.sum():
            print(f"  fell {lo:.2f}-{hi:.2f}: {i.sum():7d} calls, said {R[i, 2].mean():.3f}, landed {R[i, 5].mean():.3f}, gap {R[i, 5].mean() - R[i, 2].mean():+.3f}, price {np.mean(MARGIN_FAIR / R[i, 2]):.2f}")
    h = R[:, 3] >= 0.5
    for nm, i in (("held (still >50% under every question)", h), ("broke", ~h)):
        print(f"  {nm}: {i.sum()} calls, said {R[i, 2].mean():.3f}, landed {R[i, 5].mean():.3f}, gap {R[i, 5].mean() - R[i, 2].mean():+.3f}")
    for what in ("one", "pick"):
        print(what)
        for name in ("now", "held", "robust"):
            S = np.concatenate(tot[what][name])
            pr = MARGIN_FAIR / S[:, 2]
            n = len(S)
            land = S[:, 5].mean()
            se = np.sqrt(land * (1 - land) / n)
            print(f"  {name:7s}: {n:6d}, landed {land:.3f} (+/-{1.96 * se:.3f}), said {S[:, 2].mean():.3f}, avg price {pr.mean():.2f}, return {np.mean(S[:, 5] * pr) - 1:+.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
