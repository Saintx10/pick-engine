"""THE DECISION: three readings of the match must agree before the Machine says anything.

    Ledger   the match simulated from the clubs' numbers alone
    Story    the match simulated after the story's threads have had their say
    Echo     matches priced like this one, and how they ended (goals, corners, shots, fouls, cards)

Every market on the list that a bookmaker prices at 1.30 or more is a thought. Each reading says what that
price is worth to it (its chance x the price); the market's worth is the lowest of the three, so one doubter is
enough to hold it back. The call is the market worth most, when that is clearly more than the stake back and Echo
(real matches) could check it: a market only the simulator can read is never more than a lean. With no agreement
the Machine still says its lean: the likeliest market no reading calls overpriced. Where no bookmaker prices the match, its own price is used
(the story's fair odds) and it says so. The score it gives is the likeliest one in which its pick lands.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from . import sim

FLOOR, TOP, CALL = 1.30, 10.0, 1.02   # the price range shown; the worth all three readings must see to call
ANCHOR, MARGIN, LEAN = 0.5, 1.07, 0.93   # each reading meets the bookmakers' fair chance halfway (a model's noise is no edge);
                             # where only one side of a market is priced, its fair chance is the price less a margin;
                             # a lean must be worth at least what an ordinary market is (0.93 once anchored)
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
        if q:
            fair = q.get("novig") or 1 / (price * MARGIN)
            reads = {k: v and (ANCHOR * v[0] + (1 - ANCHOR) * fair * (1 - v[1]), v[1]) for k, v in reads.items()}
        worth = {k: _worth(v, price) for k, v in reads.items() if v}     # with its own (fair) price, the story's is 1
        low = min(worth.values())
        doubter = min(worth, key=worth.get)
        thoughts.append({"id": cid, "price": round(float(price), 2), "book": book, "worth": round(float(low), 3),
                         "agree": bool(low >= CALL and "echo" in worth) if book else None, "doubter": doubter, "chance": cs[0],
                         "p": round(float(reads["story"][0]), 4),
                         "seen": {k: round(float(v), 3) for k, v in worth.items()}})
    if not thoughts:
        return {"call": False, "id": None, "thoughts": []}
    agreed = [t for t in thoughts if t["agree"]]
    if agreed:                               # the call: the market all three readings say is worth most
        best = max(agreed, key=lambda t: (t["worth"], t["chance"]))
    else:                                    # a lean: the likeliest market none of the readings says is overpriced
        best = max(thoughts, key=lambda t: (t["worth"] >= LEAN, t["chance"]))
    return {"call": bool(best["agree"]) if best["book"] else False, **best, "score": score(F_story, best["id"]),
            "ladder": ladder(thoughts), "thoughts": sorted(thoughts, key=lambda t: -t["worth"])[:8]}


BANDS = ((1.30, 1.6), (1.6, 2.2), (2.2, 3.5), (3.5, TOP + 0.01))


def ladder(thoughts: list[dict], each: int = 3) -> list[dict]:
    """The match's other answers for slips of any size: in each price band, the likeliest markets no reading calls
    overpriced (a slip of ten legs at 100 needs short prices; three legs at 10 need longer ones)."""
    out = []
    for lo, hi in BANDS:
        band = [t for t in thoughts if lo <= t["price"] < hi and t["worth"] >= LEAN]
        out += sorted(band, key=lambda t: -t["p"])[:each]
    return out


def score(F: dict, cid: str) -> str:
    """The likeliest scoreline among the simulated matches in which the pick lands."""
    r = CATALOG[cid]["rule"]
    win = np.asarray(eval(r["win"], {"__builtins__": {}}, F), bool)
    hg, ag = F["hg"][win], F["ag"][win]
    if not len(hg):
        hg, ag = F["hg"], F["ag"]
    (h, a), _ = Counter(zip(hg.tolist(), ag.tolist())).most_common(1)[0]
    return f"{h}-{a}"
