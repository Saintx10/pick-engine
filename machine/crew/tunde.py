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


def holds(P: dict, cid: str, price: float, fair: float, seed: int = 7) -> int:
    """How many of the nudged worlds still see the pick worth its price (worth as machine/cortex/pick.py reckons it)."""
    rng, entry, held = np.random.default_rng(seed), [pick.CATALOG[cid]], 0
    for i in range(WORLDS):
        Q = copy.deepcopy(P)
        for k in ("g", "s", "t", "c", "f", "y"):
            Q[k] = [v * float(rng.lognormal(0, SPREAD)) for v in Q[k]]
        win, push = sim.read(sim.simulate(Q, 3000, seed + 11 + i), entry)[cid]
        held += (pick.ANCHOR * win + (1 - pick.ANCHOR) * fair * (1 - push)) * price + push >= 1.0
    return held


def check(D: dict, P: dict, quotes: dict, seed: int) -> dict:
    """The decision, after Tunde: a call that doesn't hold in most worlds is said as a lean."""
    if not D.get("call"):
        return D
    q = quotes.get(D["id"]) or {}
    n = holds(P, D["id"], D["price"], q.get("novig") or 1 / (D["price"] * pick.MARGIN), seed)
    return {**D, "tunde": [n, WORLDS], "call": n >= NEED}
