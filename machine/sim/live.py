"""The new Machine on a live match (R21, 10 Dec 2026): read, simulate, pattern, cross-check, pick.

The brain reads the match four ways; each reading is played out at three tempos (12 scenarios, 5,000 simulated
matches each); every simulated match is a story; the pattern is what the stories keep saying (who wins, how
many goals, whether both sides score, each only where the simulations agree); every market selection is
settled on every simulated match. A selection can be published only when the pattern backs it (it lands in
nearly every simulated match that follows the pattern), it holds in all 12 scenarios, and it pays 1.30 or more.
Of those, the brain's surest. Blind test, 10 Dec 2026, 3 unseen seasons: see data/v1/rules.json R21.

R22 (11 Dec 2026): real prices only. The 1.30 used to be the Machine's own price (0.95 / its chance) wherever the
bookmakers had no quote, which was most calls (corners, cards, combos). A price the Machine sets for itself is not
a price anyone pays, and the record showed it: 194 settled calls stated ~69%, landed 64%, return -10.5%, while
1.30 needs ~77% to break even. Now a call needs (1) a bookmakers' price for that exact selection (the median of
the books quoted), at 1.30 or more, and (2) the Machine's own chance at that price to expect a return of at least
MIN_EDGE. No quote, or no edge at the price on offer: no call.
"""
from __future__ import annotations

import numpy as np

from .. import labels as LB
from . import (BACKED, FLOOR, HOLDS, MARGIN_FAIR, N_STORIES, READS, TEMPOS, market_ids, simulate)

BOOKMAKERS_ONLY = True        # R22: a call needs a real bookmakers' price for its own selection
MIN_EDGE = 0.03               # R22: and the Machine's chance x that price must be at least 1.03 (an expected +3%)
PATTERN = 0.50                 # a part of the story is in the pattern when it happens in at least this share of the simulations
N_LIVE = 5000
_R = np.arange(N_STORIES) // 6
_B = (np.arange(N_STORIES) % 6) // 2
_T = np.arange(N_STORIES) % 2


def pattern(story_n: np.ndarray) -> tuple[np.ndarray, list[tuple[str, int]]]:
    tot = story_n.sum()
    mask, parts = np.ones(N_STORIES, bool), []
    for name, f, k in (("result", _R, 3), ("goals", _B, 3), ("both", _T, 2)):
        sh = np.array([story_n[f == v].sum() for v in range(k)]) / max(tot, 1)
        v = int(sh.argmax())
        if sh[v] >= PATTERN:
            mask &= f == v
            parts.append((name, v))
    return mask, parts


def words(parts, home: str, away: str) -> str:
    say = {("result", 0): f"{home} win", ("result", 1): "a draw", ("result", 2): f"{away} win",
           ("goals", 0): "one goal at most", ("goals", 1): "two or three goals", ("goals", 2): "four goals or more",
           ("both", 0): "one side kept out", ("both", 1): "both sides score"}
    s = [say[p] for p in parts]
    if not s:
        return "No clear pattern: the simulations disagree about how this one goes"
    return s[0][0].upper() + s[0][1:] + (", " + ", ".join(s[1:]) if s[1:] else "")


def play(bb: dict) -> dict:
    reads = {h: (np.asarray(g, np.float32), r) for h, (g, r) in (bb.get("reads") or {}).items() if h in READS}
    if len(reads) < len(READS):
        reads = {"full": (np.asarray(bb["grid"], np.float32), bb["rates"])}
    return simulate(reads, n=N_LIVE, seed=11)


def decide(bb: dict, by_id: dict, home: str, away: str, quotes: dict | None = None, floor: float = FLOOR,
           sims: dict | None = None, testimonies: list[dict] | None = None) -> dict:
    """{"pick": call or None, "story": words, "parts": pattern, "scenarios": 12, "calls": the qualifiers, surest first}"""
    from ..blackbox import live2 as L2
    ids = market_ids()
    sims = sims or play(bb)
    sn = sum(v["story_n"] for v in sims.values())
    mask, parts = pattern(sn)
    shares = np.stack([v["win"].sum(0) / v["n"] for v in sims.values()])
    worst = shares.min(0)
    inside = sum(v["win"][mask].sum(0) for v in sims.values()) / max(sn[mask].sum(), 1)
    calls = []
    for j, mid in enumerate(ids):
        e, p = by_id.get(mid), bb["chances"].get(mid)
        if e is None or p is None or not LB.allowed(e["market"], e["selection"]):
            continue
        q = (quotes or {}).get(mid) or {}
        book = q.get("median") or q.get("best")
        if BOOKMAKERS_ONLY and not book:          # R22: no real price, no call
            continue
        price = float(book) if book else MARGIN_FAIR / max(p, 1e-6)
        pw = L2.win_chance(bb, mid, p)
        if price < floor or pw < 0.5 or worst[j] <= HOLDS or (parts and inside[j] < BACKED) or L2.collapses(bb, mid):
            continue
        edge = pw * price - 1
        if BOOKMAKERS_ONLY and edge < MIN_EDGE:   # R22: no expected return at the price on offer, no call
            continue
        calls.append({"id": mid, "market": e["market"], "selection": e["selection"], "price": round(price, 2),
                      "priced_by": "bookmakers" if book else "the Machine", "held": int((shares[:, j] > HOLDS).sum()),
                      "held_in": [bool(x) for x in shares[:, j] > HOLDS],
                      "_p": round(pw, 4), "_worst": round(float(worst[j]), 4), "_inside": round(float(inside[j]), 4),
                      "refund": round(L2.refund(bb, mid), 4), "edge": round(float(edge), 4),
                      "books": q.get("books")})
    calls.sort(key=lambda c: (-c["_p"], -c["_worst"]))
    # the Hearing (machine/hearing): every call cross-examined by what the fixture says; a seated witness that
    # contradicts it stops it, an unseated one is only heard
    if testimonies:
        from .. import hearing as HR
        sw = sum(v["win"] for v in sims.values())
        kept = []
        for c in calls:
            c["hearing"] = HR.cross_examine(testimonies, sw, sn, ids.index(c["id"]), market=(c["market"], c["selection"]))
            if not HR.stopped(c["hearing"]):
                kept.append(c)
        calls = kept
    scen = [{"read": READS[h], "tempo": t, "goals": [round(x, 2) for x in v["goals"]]} for (h, t), v in sims.items()]
    return {"pick": calls[0] if calls else None, "story": words(parts, home, away), "parts": parts,
            "testimony": [{"witness": t["witness"], "says": t["says"]} for t in (testimonies or [])],
            "scenarios": scen, "n_sims": int(sum(v["n"] for v in sims.values())),
            "calls": calls[:12] + [c for c in calls[12:] if c["price"] >= 1.40][:6]}     # room for THE ASSET's band
