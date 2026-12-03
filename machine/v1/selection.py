"""The whole picking process, tested blind.

Each market type was tested on its own; but choosing the single most unusual
of 1,100 markets in a match finds something that looks unusual by luck in
almost every match. So the bar is set by replaying exactly what the Machine
does, on 8,000 matches since July 2022 that the models never saw:

    for each match: every market type's (blind) model reads it, the market
    furthest from normal (weighted by its type's blind reliability) is the
    candidate call; at each distance from normal, how far from normal did
    those calls really land?

The Machine's bar is the smallest distance at which its chosen calls kept
75%+ of the distance claimed and landed 20+ points above an ordinary match:
a strong signal, not just a real one (on the 8,000 unseen matches, real but
smaller signals existed in almost every match). Below it, silence.

    python -m machine.v1.selection
"""
from __future__ import annotations

import gzip
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from . import markets as MK

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "data" / "v1" / "selection_report.json"
STRONG = 0.20
GRID = [0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.23, 0.26, 0.30]


def _group(market: str) -> str:
    import re
    return "cards" if re.search(r"Booking|Card|Sending Off", market) else "corners" if "Corner" in market else "goals and result"


G = ["goals and result", "cards", "corners"]


def _choose(idx, df, X, A, B, fam, thr, rel) -> pd.DataFrame:
    """Replay the Machine's choice on each match in idx (blind models): among the calls it trusts, the one
    with the highest honest chance x strength (engine.rank, R4)."""
    lg = df["league"].to_numpy()[idx]
    br = np.full(len(idx), -1.0)
    bs, ba, by, bg, bp, bb = (np.full(len(idx), -1.0), np.zeros(len(idx)), np.zeros(len(idx)), np.zeros(len(idx), int),
                              np.zeros(len(idx)), np.zeros(len(idx)))
    bmk = np.empty(len(idx), dtype=object)
    for name, f in B["families"].items():
        if thr.get(name) is None:
            continue
        entries = {e["id"]: e for e in fam[name]}
        n = len(f["ids"])
        D = pd.concat([X.iloc[np.repeat(idx, n)].reset_index(drop=True),
                       pd.concat([f["enc"]] * len(idx), ignore_index=True)], axis=1)
        p = f["model"].predict_proba(D)[:, 1].reshape(len(idx), n)
        for j, mid in enumerate(f["ids"]):
            nr = B["normal"].get(mid)
            if not nr:
                continue
            y, ok = MK.labels(entries[mid], A)
            base = np.array([nr.get(l, nr["_all"]) for l in lg])
            above = p[:, j] - base
            r_ = min(max(rel.get(name, 0), 0), 1)
            s = np.maximum(above, 0) * r_
            rk = (base + r_ * above) * s                       # honest chance x strength
            win = ok[idx] & (above >= thr[name]) & (rk > br)
            br[win] = rk[win]
            bs[win], ba[win], by[win], bp[win], bb[win] = s[win], above[win], y[idx][win], p[win, j], base[win]
            bg[win] = G.index(_group(entries[mid]["market"]))
            bmk[win] = entries[mid]["market"]
    m = bs >= 0
    return pd.DataFrame({"strength": bs[m], "rank": br[m], "above": ba[m], "y": by[m], "group": [G[g] for g in bg[m]],
                         "p": bp[m], "base": bb[m], "league": lg[m], "pos": np.asarray(idx)[m],
                         "date": df["date"].to_numpy()[np.asarray(idx)[m]], "market": bmk[m]})


MIN_CUP = 40     # calls a competition must have made, blind, before its record counts


def run(df: pd.DataFrame, X: pd.DataFrame, sample: int = 8000) -> dict:
    from . import cups as CU
    with gzip.open(MK.BLIND_MODELS, "rb") as fh:
        B = pickle.load(fh)
    live = MK.load()
    rel = {n: f["reliability"] for n, f in live["families"].items()}
    thr = {n: f["threshold"] for n, f in live["families"].items()}
    A = MK.actuals(df)
    fam = MK.families()
    cup = df["league"].isin(list(CU.CODES)).to_numpy()
    # the bar: league matches only (as every version before)
    idx = np.where((df["date"] >= MK.CUT).to_numpy() & ~cup)[0]
    idx = np.random.default_rng(7).choice(idx, size=min(sample, len(idx)), replace=False)
    R = _choose(idx, df, X, A, B, fam, thr, rel)
    curve, bar = [], None
    for t in GRID:
        s = R[R["above"] >= t]
        if len(s) < 100:
            break
        said, landed = float(s["above"].mean()), float((s["y"] - s["base"]).mean())
        curve.append({"from": t, "share_of_matches": round(len(s) / len(idx), 3), "n": int(len(s)),
                      "said_above_normal": round(said, 4), "landed_above_normal": round(landed, 4),
                      "hit": round(float(s["y"].mean()), 4),
                      "groups": s["group"].value_counts(normalize=True).round(3).to_dict()})
        if bar is None and landed >= MK.KEEP * said and landed >= STRONG:
            bar = t
    # each cup and European competition, on every one of its unseen matches: does the same
    # process, at the same bar, really know something there? Until it does, the competition is silent.
    comps, proven = {}, []
    from ..doctrine.lang import current as doctrine
    measured, bar = bar, doctrine().speak      # the Doctrine decides when it speaks; the curve above is information
    cidx = np.where((df["date"] >= MK.CUT).to_numpy() & cup)[0]
    if bar is not None and len(cidx):
        C = _choose(cidx, df, X, A, B, fam, thr, rel)
        allc = pd.Series(df["league"].to_numpy()[cidx]).value_counts()
        for code in CU.CODES:
            s = C[(C["league"] == code) & (C["above"] >= bar)]
            said = float(s["above"].mean()) if len(s) else None
            landed = float((s["y"] - s["base"]).mean()) if len(s) else None
            ok = len(s) >= MIN_CUP and landed >= MK.KEEP * said and landed >= STRONG
            comps[code] = {"unseen_matches": int(allc.get(code, 0)), "calls": int(len(s)),
                           "said_above_normal": None if said is None else round(said, 4),
                           "landed_above_normal": None if landed is None else round(landed, 4),
                           "hit": round(float(s["y"].mean()), 4) if len(s) else None, "proven": bool(ok)}
            if ok:
                proven.append(code)
    rep = {"matches": int(len(idx)), "bar": bar, "measured_bar": measured, "curve": curve, "competitions": comps,
           "proven_competitions": proven}
    REPORT.write_text(json.dumps(rep, indent=1))
    art = MK.load()
    art["pick_bar"] = bar
    art["proven_comps"] = proven
    with gzip.open(MK.MODEL, "wb", compresslevel=6) as fh:
        pickle.dump(art, fh)
    print(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    from . import score as SC
    df, X, *_ = SC.prepare()
    run(df, X)
