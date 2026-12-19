"""The new Machine on a live match (R21, 10 Dec 2026): read, simulate, pattern, cross-check, pick.

The brain reads the match four ways; each reading is played out at three tempos (12 scenarios, 5,000 simulated
matches each); every simulated match is a story; the pattern is what the stories keep saying (who wins, how
many goals, whether both sides score, each only where the simulations agree); every market selection is
settled on every simulated match. A selection can be published only when the pattern backs it (it lands in
nearly every simulated match that follows the pattern), it holds in all 12 scenarios, and it pays 1.30 or more
(the bookmakers' price where they price it, as a gate only; else the Machine's own). Of those, the brain's
surest. Blind test, 10 Dec 2026, 3 unseen seasons: see data/v1/rules.json R21.
"""
from __future__ import annotations

import numpy as np

from .. import labels as LB
from ..agents import strategist as SG
from . import (BACKED, FLOOR, HOLDS, N_STORIES, READS, market_ids, simulate)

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


def clarity(p: float, normal: float) -> float:
    """How clearly a match says a call: how far it lifts the chance above an ordinary match's, times the chance.
    0.97 against an ordinary 0.95 says little (0.019); 0.70 against 0.55 says five times more (0.105)."""
    return (p - normal) * p


def decide(bb: dict, by_id: dict, home: str, away: str, quotes: dict | None = None, floor: float = FLOOR,
           sims: dict | None = None, testimonies: list[dict] | None = None, normals: dict | None = None) -> dict:
    """{"pick": call or None, "story": words, "parts": pattern, "scenarios": 12, "calls": the qualifiers, surest first}

    THE BOARD (18 Dec 2026, Admin: "decisive, no hedging"). A call qualifies when, with the loop's lesson applied
    (the echo taken out, machine/loop.py), it is more likely than not, holds in all 12 scenarios and the pattern
    backs it. The pick is the CLEAREST thing the match says: of the qualifiers, the one this match lifts furthest
    above an ordinary match, weighted by its chance ((p - normal) x p). Not the surest: with no floor the surest
    is a near-certainty (+4 handicap at 1.03) on most matches and says nothing about them. Backtest on every
    graded option (29 days, 396 matches, loop applied): landed 65.9% when it said 67.1%, fair odds near 1.51,
    a near-certainty (under 1.15) on 4.5% of matches; the surest: 61%, KL x chance: 15%.
    No price floor ("too short, not worth it" is gone): the price is only what to play it at, the bookmakers' where they price it, else the Machine's fair price. `floor` is kept for old callers and
    is not read."""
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
        book = q.get("best")           # the best real price for this exact market (19 Dec: the price you can get)
        # the brain's chance through the strategist's blind-tested correction (machine/agents/strategist.py):
        # the brain says ~71% where ~67% lands, so its own price is set from the corrected chance
        raw = L2.win_chance(bb, mid, p)
        nm = (normals or {}).get(mid)
        pw = SG.chance(raw, e["market"], nm)
        price = float(book) if book else 1.0 / max(pw, 1e-6)
        if pw < 0.5 or price <= 1.0 or worst[j] <= HOLDS or (parts and inside[j] < BACKED) or L2.collapses(bb, mid):
            continue
        calls.append({"id": mid, "market": e["market"], "selection": e["selection"], "price": round(price, 2),
                      "priced_by": (q.get("book") or "bookmakers") if book else "the Machine", "real": bool(book), "held": int((shares[:, j] > HOLDS).sum()),
                      "held_in": [bool(x) for x in shares[:, j] > HOLDS],
                      "_p": round(pw, 4), "_p_raw": round(raw, 4), "_worst": round(float(worst[j]), 4), "_inside": round(float(inside[j]), 4),
                      "normal": None if nm is None else round(float(nm), 4), "voice": None if nm is None else round(pw - float(nm), 4),
                      "clarity": None if nm is None else round(clarity(pw, float(nm)), 6),
                      "refund": round(L2.refund(bb, mid), 4)})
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
    # the pick: the surest call the match raises above an ordinary one; with no normals to hear it by, the surest
    # the pick (19 Dec 2026, Admin): at a real bookmaker price of `floor` (1.30) or more when one exists; else the
    # clearest call at the Machine's own price of `floor` or more, marked as having no bookmaker price
    raised = [c for c in calls if (c["voice"] or 0) > 0 or not normals]
    best = lambda pool: max(pool, key=lambda c: (c["clarity"] or 0, c["_p"])) if pool else None
    pick = best([c for c in raised if c["real"] and c["price"] >= floor]) or best([c for c in raised if not c["real"] and c["price"] >= floor])
    if pick is not None:
        calls.remove(pick)
        calls.insert(0, pick)
    return {"pick": pick, "story": words(parts, home, away), "parts": parts,
            "testimony": [{"witness": t["witness"], "says": t["says"]} for t in (testimonies or [])],
            "scenarios": scen, "n_sims": int(sum(v["n"] for v in sims.values())),
            "calls": calls[:12] + [c for c in calls[12:] if c["price"] >= 1.40][:6]}     # room for THE ASSET's band
