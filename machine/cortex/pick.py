"""THE DECISION: three readings of the match must agree before the Machine says anything.

    Ledger   the match simulated from the clubs' numbers alone
    Story    the match simulated after the story's threads have had their say
    Echo     matches priced like this one, and how they ended (goals, corners, shots, fouls, cards)

Every market on the list that a bookmaker prices at 1.30 or more is a thought. Each reading says what that
price is worth to it (its chance x the price); the market's worth is the lowest of the three, so one doubter is
enough to hold it back. The call is the market worth most, when that is clearly more than the stake back. With no
agreement the Machine still says its lean, as a lean. Where no bookmaker prices the match, its own price is used
(the story's fair odds) and it says so. The score it gives is the likeliest one in which its pick lands.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from . import sim

FLOOR, TOP, CALL, SILENT_ECHO = 1.30, 10.0, 1.02, 1.06   # price range shown; worth needed to call; when Echo is blind
ANCHOR = 0.5    # each reading is met halfway by the bookmakers' own fair chance, so a model's noise is not an edge
CATALOG = {e["id"]: e for e in sim.CATALOG}


def _worth(c: tuple, price: float) -> float:
    win, push = c
    return win * price + push


def decide(R_ledger: dict, R_story: dict, R_echo: dict, quotes: dict | None, F_story: dict) -> dict:
    """-> {"call": bool, "id", "price", "book", "worth", "score", "thoughts": [...]}."""
    thoughts = []
    for cid, cs in R_story.items():
        q = (quotes or {}).get(cid)
        if q:
            price, book = q["best"], q.get("book")
        else:
            if quotes:                       # a priced match: only priced markets are thought about
                continue
            price, book = (1 - cs[1]) / max(cs[0], 1e-9), None       # the Machine's own fair price
        if price < FLOOR or price > TOP:
            continue
        reads = {"ledger": R_ledger.get(cid), "story": cs, "echo": R_echo.get(cid)}
        if q and q.get("novig"):
            reads = {k: v and (ANCHOR * v[0] + (1 - ANCHOR) * q["novig"] * (1 - v[1]), v[1]) for k, v in reads.items()}
        worth = {k: _worth(v, price) for k, v in reads.items() if v}     # with its own (fair) price, the story's is 1
        low, need = min(worth.values()), CALL if "echo" in worth else SILENT_ECHO
        doubter = min(worth, key=worth.get)
        thoughts.append({"id": cid, "price": round(float(price), 2), "book": book, "worth": round(float(low), 3),
                         "agree": bool(low >= need) if book else None, "doubter": doubter, "chance": cs[0],
                         "seen": {k: round(float(v), 3) for k, v in worth.items()}})
    if not thoughts:
        return {"call": False, "id": None, "thoughts": []}
    if quotes:
        best = max(thoughts, key=lambda t: (t["agree"], t["worth"], t["chance"]))
    else:                                    # no bookmaker anywhere: the likeliest market the other readings don't doubt
        best = max(thoughts, key=lambda t: (t["worth"] >= 0.97, t["chance"]))
    thoughts.sort(key=lambda t: -t["worth"])
    return {"call": bool(best["agree"]) if best["book"] else False, **best, "score": score(F_story, best["id"]),
            "thoughts": thoughts[:8]}


def score(F: dict, cid: str) -> str:
    """The likeliest scoreline among the simulated matches in which the pick lands."""
    r = CATALOG[cid]["rule"]
    win = np.asarray(eval(r["win"], {"__builtins__": {}}, F), bool)
    hg, ag = F["hg"][win], F["ag"][win]
    if not len(hg):
        hg, ag = F["hg"], F["ag"]
    (h, a), _ = Counter(zip(hg.tolist(), ag.tolist())).most_common(1)[0]
    return f"{h}-{a}"
