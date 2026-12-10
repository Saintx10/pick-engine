"""Blind test of the Socratic step (9 Dec 2026).

For each year from Jul 2024, brain v2 is taught only on matches before it, then asked about that year's
matches four ways: as it is, and with one support taken away each time (the fixture's meetings, the
detective file, all but the last 5 matches of each club). Saved for scoring by socratic_score.py.

    python -m machine.evidence.socratic_blind /tmp/bb_feed_ctx.pkl /tmp/bb_labels.npz /tmp/socratic.pkl
"""
from __future__ import annotations

import pickle
import sys
import time

import numpy as np
import torch

from ..blackbox import train2 as TR
from ..blackbox.feed import GOALS

CUTS = ["2024-07-01", "2025-07-01", "2026-07-01", "2027-07-01"]


def ask(model, D, idx, how, ctx_mean, chunk=4096):
    model.eval()
    P, G, R = [], [], []
    with torch.no_grad():
        for s in range(0, len(idx), chunk):
            j = idx[s:s + chunk]
            t = lambda a: torch.as_tensor(a[j], dtype=torch.float32)
            sh, sa, fx, now, ctx = t(D["seq_h"]), t(D["seq_a"]), t(D["fixture"]), t(D["now"]), t(D["ctx"])
            if how == "no_meetings":
                fx = torch.zeros_like(fx)
            elif how == "no_file":
                ctx = torch.as_tensor(np.broadcast_to(ctx_mean, ctx.shape).copy(), dtype=torch.float32)
            elif how == "last5":
                sh, sa = sh.clone(), sa.clone()
                sh[:, :-5], sa[:, :-5] = 0, 0
            score, _r, mk = model(sh, sa, fx, torch.cat([now, ctx], 1), torch.as_tensor(D["league"][j], dtype=torch.long))
            P.append(torch.sigmoid(mk).numpy().astype(np.float16))
            G.append(torch.softmax(score, 1).reshape(-1, GOALS, GOALS).numpy().astype(np.float16))
            R.append(torch.exp(_r).numpy().astype(np.float32))
    return np.concatenate(P), np.concatenate(G), np.concatenate(R)


def main(feed, labels, out, first="0"):
    D = pickle.load(open(feed, "rb"))
    z = np.load(labels, allow_pickle=True)
    L = {"Y": z["Y"], "OK": z["OK"]}
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"] & (when >= np.datetime64("2002-01-01"))
    res = {"ids": list(z["ids"]), "folds": []}
    for a, b in list(zip(CUTS, CUTS[1:]))[int(first):int(first) + 1]:
        a, b = np.datetime64(a), np.datetime64(b)
        test = np.where(ok & (when >= a) & (when < b))[0]
        if not len(test):
            continue
        pool = np.where(ok & (when < a))[0]
        last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
        stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
        tr = np.setdiff1d(pool, stop)
        t0 = time.time()
        model, best = TR.fit(D, L, tr, stop, epochs=12, seed=7, log=lambda x: print(x, flush=True))
        ctx_mean = D["ctx"][tr].mean(0).astype(np.float32)
        # the base rate of every market in the matches it was taught on: what an ordinary match does
        hit, seen = np.zeros(L["Y"].shape[1]), np.zeros(L["Y"].shape[1])
        for s in range(0, len(tr), 20000):            # in pieces: the whole of it at once is gigabytes
            j = tr[s:s + 20000]
            ok_ = L["OK"][j].astype(bool)
            hit += (L["Y"][j].astype(bool) & ok_).sum(0)
            seen += ok_.sum(0)
        normal = hit / np.maximum(seen, 1)
        fold = {"from": str(a), "test": test, "normal": normal, "dates": when[test]}
        for how in ("full", "no_meetings", "no_file", "last5"):
            fold[how] = ask(model, D, test, how, ctx_mean)
        res["folds"].append(fold)
        print(f"fold {a}: {len(test)} matches, {time.time() - t0:.0f}s", flush=True)
        pickle.dump(res, open(out, "wb"))


if __name__ == "__main__":
    torch.set_num_threads(2)
    main(*sys.argv[1:5])
