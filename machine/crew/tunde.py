"""Tunde: simulations and game theory. He runs the simulator, and before a call goes out he plays the match again
in worlds where the numbers are a little wrong: each side's goals, shots, corners, fouls and cards nudged up or down
by about a tenth, at random, six times. A bettor who is right only when the numbers are exactly right has no edge,
so the call stands only if it is still worth its price in five of those six worlds; if not, it becomes a lean.
"""
from __future__ import annotations

import copy

import numpy as np

from ..cortex import pick, sim

WORLDS, NEED, SPREAD = 6, 5, 0.10


def holds(P: dict, f: list | None, cid: str, price: float, book: float | None, seed: int = 7) -> int:
    """How many of the nudged worlds still see the pick worth its price. The result and goals are the bookmakers' own
    fair chances (f), so a priced match nudges those; everything else nudges the Ledger's numbers."""
    rng, entry, held = np.random.default_rng(seed), [pick.CATALOG[cid]], 0
    for i in range(WORLDS):
        Q = copy.deepcopy(P)
        for k in ("g", "s", "t", "c", "f", "y"):
            Q[k] = [v * float(rng.lognormal(0, SPREAD if k != "g" or not f else SPREAD / 3)) for v in Q[k]]
        win, push = sim.read(sim.simulate(Q, 3000, seed + 11 + i), entry)[cid]
        chance = pick.ANCHOR * win + (1 - pick.ANCHOR) * book * (1 - push) if book else (win + (1 - push) / (price * pick.MARGIN)) / 2
        held += chance * price + push >= pick.CALL - 0.02
    return held


def check(D: dict, P: dict, f: list | None, quotes: dict, seed: int) -> dict:
    """The decision, after Tunde: a call that doesn't hold in most worlds is said as a lean."""
    if not D.get("call"):
        return D
    n = holds(P, f, D["id"], D["price"], (quotes.get(D["id"]) or {}).get("novig"), seed)
    return {**D, "tunde": [n, WORLDS], "call": n >= NEED}
