"""Does each witness of the Hearing know anything? (10 Dec 2026)

On the unseen seasons already simulated (sim_cache.py), the R21 pick of every match is cross-examined by every
witness that testified. A witness's lean earns a SEAT only if, in EVERY season tested, the picks it contradicted
lost clearly more often than the picks it did not contradict (by SEAT_GAP or more, with at least MIN_N
contradicted picks a season). Nothing else writes data/v1/hearing/seats.json.

    python -m machine.evidence.hearing_blind /tmp/bb_feed_ctx.pkl /tmp/simcache0.pkl,/tmp/simcache1.pkl,/tmp/simcache2.pkl [write]
"""
from __future__ import annotations

import json
import pickle
import sys
from collections import defaultdict
from datetime import date

import numpy as np

from .. import hearing as H
from ..blackbox import context as CX
from ..sim import live as SL

SEAT_GAP, MIN_N = 0.08, 10


def r21_pick(r: dict, n: int) -> int | None:
    """The R21 rule on a cached match: backed by the pattern, held in all 12, 1.30+, the brain's surest."""
    w, worst = r["scen"].sum(0) / (12 * n), (r["scen"] / n).min(0)
    m, parts = SL.pattern(r["sn"])
    inside = r["sw"][m].sum(0) / max(r["sn"][m].sum(), 1)
    ok = r["ok"] & (0.95 / np.maximum(r["Pc"], 1e-6) >= 1.30) & (r["Pw"] >= 0.5) & (worst > 0.5)
    if parts:
        ok &= inside >= 0.8
    if not ok.any():
        return None
    j = np.where(ok)[0]
    return int(j[np.argmax(r["Pw"][j])])


def main(feed, caches, write=None, only=None):
    only = only.split(",") if only else None
    D = pickle.load(open(feed, "rb"))
    fr = D["frame"]
    mgr = CX.managers(fr)
    from .winscale_blind import catalog
    cat = None
    per = defaultdict(lambda: defaultdict(lambda: {"c": [], "rest": [], "b": []}))   # key -> season -> lists of won
    talk = defaultdict(int)
    for s_i, path in enumerate(caches.split(",")):
        C = pickle.load(open(path, "rb"))
        cat = cat or catalog(C["ids"])
        for r in C["rows"]:
            j = r21_pick(r, C["n"])
            if j is None:
                continue
            won = bool(r["won"][j])
            T = H.hear(fr, r["i"], mgr, only=only)
            exam = H.cross_examine(T, r["sw"], r["sn"], j, market=(cat[j]["market"], cat[j]["selection"]))
            hit = {e["key"]: e["verdict"] for e in exam}
            for t in T:
                talk[t["witness"]] += 1
            for key in {H.seat_key(t) for t in T if t["allows"] is not None or t["facts"].get("against")} | set(per):
                v = hit.get(key)
                (per[key][s_i]["c"] if v == "contradicts" else per[key][s_i]["rest"]).append(won)
                if v == "backs":
                    per[key][s_i]["b"].append(won)
        print(f"season {s_i} heard", flush=True)
    print("testimonies:", dict(talk))
    out = {}
    for key, seasons in sorted(per.items()):
        rows, ok = [], True
        for s_i in sorted(seasons):
            x = seasons[s_i]
            c, rest = np.array(x["c"], float), np.array(x["rest"], float)
            gap = (rest.mean() - c.mean()) if len(c) and len(rest) else None
            rows.append({"season": s_i, "contradicted": len(c), "won_when_contradicted": None if not len(c) else round(c.mean(), 3),
                         "won_otherwise": round(rest.mean(), 3) if len(rest) else None, "backed": len(x["b"]),
                         "won_when_backed": round(np.mean(x["b"]), 3) if x["b"] else None})
            ok &= gap is not None and len(c) >= MIN_N and gap >= SEAT_GAP
        out[key] = {"seat": bool(ok and len(seasons) >= 3), "seasons": rows, "tested": date.today().isoformat(),
                    "rule": f"contradicted picks won at least {int(SEAT_GAP * 100)} points less, {MIN_N}+ of them, in every season"}
        print(key, "SEAT" if out[key]["seat"] else "no seat", rows)
    if write:
        H.SEATS.parent.mkdir(parents=True, exist_ok=True)
        H.SEATS.write_text(json.dumps({**H.seats(), **out}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
