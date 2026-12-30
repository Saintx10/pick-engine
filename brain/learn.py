"""LEARN: teach the minds.

    python -m brain.learn full     study everything up to today (what brain/study.py does every night)
    python -m brain.learn exam     study only up to EXAM_FROM, then face every match since, unseen; writes store/exam.json

Several minds study the same history from different starting points, like witnesses who never spoke to each other.
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numpy as np
import pandas as pd
import torch

from . import choose as C
from .collect import STORE
from .mind import History, Mind, live, load, look, school

MINDS, EPOCHS, EXAM_FROM = 4, 6, "2024-07-01"


def num(d) -> int:
    return (pd.Timestamp(d) - pd.Timestamp("2000-01-01")).days


def _one(job):
    seed, until, folder = job
    torch.set_num_threads(1)
    H = History(load())
    net = school(H, EPOCHS, seed, num(until) if until else None, say=lambda *a: print("mind", seed, *a, flush=True))
    p = STORE / folder
    p.mkdir(parents=True, exist_ok=True)
    torch.save({"net": {k: v.half() if v.is_floating_point() else v for k, v in net.state_dict().items()}, "comps": H.comps,
                "seen": H.after[0].shape[1], "until": until or str(H.m.date.max().date())}, p / f"{seed}.pt")


def teach(until: str | None, folder: str) -> None:
    with ProcessPoolExecutor(min(MINDS, os.cpu_count() or 2)) as ex:
        list(ex.map(_one, [(s, until, folder) for s in range(MINDS)]))


def minds(folder: str = "minds") -> list[tuple[Mind, list]]:
    out = []
    for p in sorted((STORE / folder).glob("*.pt")):
        d = torch.load(p, weights_only=True)
        net = Mind(d["seen"], len(d["comps"]))
        net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in d["net"].items()})
        out.append((net.eval(), d["comps"]))
    return out


def usual(m: pd.DataFrame, W: np.ndarray, comp: str, before: pd.Timestamp) -> np.ndarray:
    """What is ordinary in a competition: its own last twelve months. For goals, all football stands in where it has too few
    matches; for the rest (nan) the brain keeps quiet."""
    past = ((m.date < before) & (m.date >= before - pd.Timedelta(days=365))).to_numpy()
    here = past & (m.comp == comp).to_numpy()
    with np.errstate(all="ignore"):
        n, own, wide = (~np.isnan(W[here])).sum(0), np.nansum(W[here], 0), np.nansum(W[past], 0) / np.maximum((~np.isnan(W[past])).sum(0), 1)
        return np.where(n >= 100, own / np.maximum(n, 1), np.where(np.isin(C.FAMILY, ["result", "goals"]), wide, np.nan))


LIBRARY = "2019-07-01"                              # from here on the exam keeps what each mind said, to look back on


def exam() -> dict:
    """Face every match since EXAM_FROM as if it were that morning, and count what landed."""
    from .leagues import AMERICAS, EUROPE, TOP
    m = load()
    H0 = look(m)
    first, start, W = int((m.date < pd.Timestamp(LIBRARY)).sum()), int((m.date < pd.Timestamp(EXAM_FROM)).sum()), C.won(H0)
    said, juries, H = [], [], None
    for net, comps in minds("exam"):
        H = History(m, comps=comps) if H is None else H
        with torch.no_grad():
            r = live(net, H, out=first, read=lambda q, c, v: np.concatenate([C.chances(q, c), v.numpy()], 1).astype("float32"))[1]
        n = len(C.NAMES)
        said += [z[start - first:, :n] for z in r]
        juries.append(C.recall(r[0][start - first:, n:], r[0][:start - first, n:], W[first:start]))
    x, W = m.iloc[start:].reset_index(drop=True), W[start:]
    U, month = np.zeros((len(x), n)), x.date.dt.to_period("M")
    whole = C.won(H0)
    for q in month.unique():                                   # what is ordinary, as it stood at the start of each month
        for c in x.comp[month == q].unique():
            U[((x.comp == c) & (month == q)).to_numpy()] = usual(m, whole, c, q.to_timestamp())
    said, juries, at = np.stack(said), np.concatenate(juries), np.arange(len(x))
    here = x.comp.isin([v[1] for v in {**TOP, **AMERICAS}.values()]).to_numpy()

    def sit(may, rows=here):
        j, firm, _ = C.decide(said, juries, U, may)
        r, q = W[at, j], said.mean(0)[at, j]
        return j, firm, r, q, rows & ~np.isnan(r)

    # It has to earn the right to speak on a subject: alone on it, and again when the subjects compete for the pick, no more of
    # its claims may miss than its own belief allowed for (give or take luck).
    good, subjects = [str(f) for f in dict.fromkeys(C.FAMILY)], {}
    for f in list(good):
        j, firm, r, q, k = sit(C.FAMILY == f)
        subjects[f] = {"landed": int(r[k].sum()), "missed": int((1 - r[k]).sum())}
        if r[k].mean() < q[k].mean() - .02:
            good.remove(f)
    while True:
        j, firm, r, q, k = sit(np.isin(C.FAMILY, good))
        short = {}
        for f in good:
            z = k & (C.FAMILY[j] == f)
            if z.sum() >= 30:
                short[f] = (q[z].mean() - r[z].mean()) / np.sqrt(q[z].mean() * (1 - q[z].mean()) / z.sum())
        worst = max(short, key=short.get)
        if short[worst] <= 2:
            break
        good.remove(worst)
    for f in subjects:
        subjects[f]["earned"] = f in good
    tell = lambda z: {"landed": int(r[z].sum()), "missed": int((1 - r[z]).sum())}
    any_ = ~np.isnan(r)
    return {"studied_until": EXAM_FROM, "exam_to": str(x.date.max().date()), "leagues": tell(k), "europe": tell(any_ & x.comp.isin(EUROPE).to_numpy()), "nations": tell(any_ & (x.comp == "INT").to_numpy()),
            "open_matches": tell(k & ~firm), "chosen_from": {f: tell(k & (C.FAMILY[j] == f)) for f in good}, "subjects": subjects,
            "by_league": {c: tell(k & (x.comp == c).to_numpy()) for c in x.comp[here].unique()},
            "claims": {n: tell(k & (np.array(C.NAMES)[j] == n)) for n in pd.Series(np.array(C.NAMES)[j[k]]).value_counts().index}}


def earned() -> np.ndarray:
    """Which claims it may use for a pick (store/exam.json)."""
    d = json.loads((STORE / "exam.json").read_text())["subjects"]
    return np.isin(C.FAMILY, [f for f, v in d.items() if v["earned"]])


if __name__ == "__main__":
    if "exam" in sys.argv:
        if "--mark-only" not in sys.argv:                       # else: the same minds, marked again
            teach(EXAM_FROM, "exam")
        out = exam()
        (STORE / "exam.json").write_text(json.dumps(out, indent=1))
        print(json.dumps(out, indent=1))
    else:
        teach(None, "minds")
