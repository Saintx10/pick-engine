"""Blind test (10 Dec 2026): every market on one scale, the chance the bet WINS.

Brain v2 learns a market with a refund (Draw No Bet, handicap 0, Home No Bet, a whole-number line) without
the refunded matches, so its chance there is "if it isn't refunded". On 9 Dec five of nine picks were Draw
No Bet Away: none won. Here the old rule and the same rule on the win scale choose on the same unseen
matches (Jul 2024 - Dec 2026, brain v2 retaught before each season):

    old   more likely than not, and furthest above an ordinary match, both "if not refunded"
    new   the same, on the chance the bet wins: p x (1 - chance of a refund); a refund's chance comes from
          the brain's own score grid where the market is settled by the score, else from how often that
          market was refunded in the seasons before

    python -m machine.evidence.winscale_blind /tmp/socratic.pkl,/tmp/socratic_b.pkl /tmp/bb_feed_ctx.pkl
"""
from __future__ import annotations

import pickle
import sys

import numpy as np

from .. import labels as LB
from ..blackbox.live import MARGIN_FAIR
from ..v1 import markets as MK

FLOOR, ONE_FLOOR = 1.30, 1.50


def catalog(ids):
    from ..brain import memory as BM
    cat = {e["id"]: e for e in BM.GRADEABLE}
    return [cat[i] for i in ids]


def outcomes(frame, cat):
    """won, pushed, known: (matches x markets) booleans from what happened."""
    A = MK.actuals(frame)
    S = {k: np.nan_to_num(v).astype(int) for k, v in A.items()}
    n, m = len(frame), len(cat)
    won, push, known = np.zeros((n, m), bool), np.zeros((n, m), bool), np.zeros((n, m), bool)
    for j, e in enumerate(cat):
        ok = np.ones(n, bool)
        for v in e["_names"]:
            ok &= ~np.isnan(A[v])
        known[:, j] = ok
        won[:, j] = np.asarray(eval(e["_win"], {"__builtins__": {}}, S), bool) & ok
        if e["_push"] is not None:
            push[:, j] = np.asarray(eval(e["_push"], {"__builtins__": {}}, S), bool) & ok
    return won, push, known


def grid_push(cat, G):
    """The chance of a refund from the score grid, for markets settled by the full-time score alone."""
    n = G.shape[0]
    hg, ag = np.meshgrid(np.arange(7), np.arange(7), indexing="ij")
    env = {"hg": hg, "ag": ag, "tg": hg + ag}
    out = np.full((n, len(cat)), np.nan, np.float32)
    flat = G.reshape(n, 49).astype(np.float32)
    flat = flat / flat.sum(1, keepdims=True)
    for j, e in enumerate(cat):
        if e["_push"] is None:
            out[:, j] = 0.0
        elif e["_names"] <= {"hg", "ag", "tg"}:
            mask = np.asarray(eval(e["_push"], {"__builtins__": {}}, env), bool).reshape(49)
            out[:, j] = flat[:, mask].sum(1)
    return out


def choose(P, normal, allowed, floor):
    """Each match's pick: more likely than not, its own price at floor+, furthest above normal."""
    cap = MARGIN_FAIR / floor
    picks = []
    for k in range(len(P)):
        m = allowed & (P[k] >= 0.5) & np.isfinite(P[k])
        j = np.where(m)[0]
        if len(j):
            picks.append((k, j[np.argmax(P[k, j] - normal[j])]))
    return picks


def main(res_paths, feed):
    parts = [pickle.load(open(x, "rb")) for x in res_paths.split(",")]
    ids = parts[0]["ids"]
    cat = catalog(ids)
    allowed = np.array([LB.allowed(e["market"], e["selection"]) for e in cat])
    has_push = np.array([e["_push"] is not None for e in cat])
    D = pickle.load(open(feed, "rb"))
    frame = D["frame"]
    when = frame["date"].to_numpy("datetime64[D]")
    won, push, known = outcomes(frame, cat)
    tot = {"old": [], "new": [], "old_one": [], "new_one": []}
    for f in [f for r in parts for f in r["folds"]]:
        start = np.datetime64(f["from"])
        before = np.where(D["scored"] & (when < start))[0]
        kb = known[before]
        push_base = (push[before] & kb).sum(0) / np.maximum(kb.sum(0), 1)
        t = f["test"]
        Pc, G = f["full"][0].astype(np.float32), f["full"][1]
        pp = grid_push(cat, G)
        pp = np.where(np.isnan(pp), push_base[None, :], pp)
        Pw = Pc * (1 - pp)
        nc = f["normal"]
        nw = nc * (1 - push_base)
        ok_ = known[t]
        price = MARGIN_FAIR / np.maximum(Pc, 1e-6)                  # the price is the same: a refund returns the stake
        for name, P, nrm in (("old", Pc, nc), ("new", Pw, nw)):
            for floor, key in ((FLOOR, name), (ONE_FLOOR, name + "_one")):
                Pm = np.where(ok_ & (price >= floor), P, np.nan)
                picks = choose(Pm, nrm, allowed, floor)
                if key.endswith("_one"):          # one a day: the furthest above normal of the day's picks
                    by_day = {}
                    for k, j in picks:
                        d = when[t[k]]
                        s = P[k, j] - nrm[j]
                        if d not in by_day or s > by_day[d][0]:
                            by_day[d] = (s, k, j)
                    picks = [(k, j) for _, k, j in by_day.values()]
                for k, j in picks:
                    i = t[k]
                    tot[key].append((won[i, j], push[i, j], price[k, j], Pc[k, j], Pw[k, j], has_push[j],
                                     "Away" in cat[j]["selection"] or "away" in cat[j]["market"].lower()))
    for key, rows in tot.items():
        a = np.array(rows, dtype=float)
        w, p, pr = a[:, 0], a[:, 1], a[:, 2]
        n = len(a)
        ret = np.mean(w * pr + p * 1.0) - 1
        print(f"{key:8s} {n:6d} picks | won {w.mean():.3f} (+/-{1.96 * np.sqrt(w.mean() * (1 - w.mean()) / n):.3f}) "
              f"refunded {p.mean():.3f} lost {1 - w.mean() - p.mean():.3f} | said(if not refunded) {a[:, 3].mean():.3f} "
              f"said(win) {a[:, 4].mean():.3f} | price {pr.mean():.2f} return {ret:+.3f} | refund markets {a[:, 5].mean():.2f}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
